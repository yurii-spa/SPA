#!/usr/bin/env python3
"""
push_to_github_batch.py — BATCHED пуш многих файлов в GitHub ОДНИМ коммитом
через GitHub Git Data API.

ЗАЧЕМ ОТДЕЛЬНЫЙ CLI: исторически batch был единственным атомарным путём, и на
него завязаны вызывающие (`scripts/safe_site_push.py`, `deploy_site_snapshot.py`,
`site_freshness_monitor.py`, `agent_novel_edge_rnd.sh`). Сегодня «N файлов = один
коммит» умеет и канонический `push_to_github.py` — РЕАЛИЗАЦИЯ У НИХ ОДНА (см.
блок делегирования ниже), этот файл остался стабильной точкой входа.

Шаги Git Data API (реализация — `push_to_github.py::batch_push`):
  1. GET  /repos/{REPO}/git/ref/heads/{branch}      → base commit sha
  2. GET  /repos/{REPO}/git/commits/{base_sha}      → base tree sha
  3. POST /repos/{REPO}/git/blobs  (per file)       → blob sha (base64)
  4. POST /repos/{REPO}/git/trees  (base_tree + entries) → new tree sha
  5. POST /repos/{REPO}/git/commits (tree, parents) → new commit sha
  6. PATCH /repos/{REPO}/git/refs/heads/{branch}    → move ref → 1 коммит, 1 CF build

Stdlib only (сеть/кодирование — в каноническом модуле, здесь только CLI).
Drop-in CLI совместим с push_to_github.py:
  python3 push_to_github_batch.py --message "msg" --files <abs paths...>
  python3 push_to_github_batch.py --message "msg" file1 file2     (positional)
  python3 push_to_github_batch.py --dry-run --files ...           (no writes)

НЕ поддерживает удаления (add/update только) — удаления через Contents API отдельно.
НЕ содержит hardcoded secrets — PAT из Keychain GITHUB_PAT_SPA (см. get_pat).
"""
import os
import sys
import argparse
import urllib.error
from pathlib import Path

REPO = "yurii-spa/SPA"
API_BASE = "https://api.github.com"
PROJECT_ROOT = Path("/Users/yuriikulieshov/Documents/SPA_Claude")

# ── Определение пути внутри репо — ОДНА реализация на оба пушера ────────────────
# Историю см. в push_to_github.py::repo_relative_path: копия этой логики здесь
# молча роняла worktree-путь в basename, и файл уезжал в КОРЕНЬ репо (для
# landing/** это значит, что страница сайта НЕ менялась, а в корне появлялся
# стрэй). Второй копии больше нет — грузим канонический модуль по явному пути
# (не через sys.path: launchd-окружение не гарантирует cwd). Не загрузился →
# падаем сразу, а не работаем со старой ловушкой.
import importlib.util as _ilu

_spec = _ilu.spec_from_file_location(
    "_push_to_github_root", Path(__file__).resolve().parent / "push_to_github.py")
if _spec is None or _spec.loader is None:
    raise RuntimeError(
        "рядом с push_to_github_batch.py не найден канонический push_to_github.py — "
        "определение пути внутри репо живёт только там. Пуш невозможен (fail-CLOSED)."
    )
_root_push = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_root_push)
repo_relative_path = _root_push.repo_relative_path
RepoPathError = _root_push.RepoPathError


# ── Реализация доставки — ОДНА, живёт в каноническом push_to_github.py ─────────
# Здесь были СВОИ копии get_pat / _api / get_base_ref / resolve_files /
# create_blob / create_tree / create_commit / update_ref / batch_push. Копия
# логики доставки — тот самый механизм, которым цикл #37 оставил CI красным
# (починили один экземпляр из двух), а цикл #40 разослал файлы в корень репо
# (вторая копия repo_relative_path). Второй копии больше нет: оба CLI зовут
# одни и те же функции, поэтому «N файлов = 1 коммит», сохранение x-бита и
# идемпотентность нельзя починить в одном пушере и забыть в другом.
get_pat = _root_push.get_pat
_api = _root_push._api
get_base_ref = _root_push.get_base_ref
resolve_files = _root_push.resolve_files
remote_tree_modes = _root_push.remote_tree_modes
tree_entry_mode = _root_push.tree_entry_mode
create_blob = _root_push.create_blob
create_tree = _root_push.create_tree
create_commit = _root_push.create_commit
update_ref = _root_push.update_ref
split_unchanged = _root_push.split_unchanged
batch_push = _root_push.batch_push
TreeModeError = _root_push.TreeModeError
BLOB_MODE = _root_push.BLOB_MODE
EXEC_MODE = _root_push.EXEC_MODE

# Страж перезаписи — тоже ОДНА реализация на оба CLI (карточка
# `agent-shared-doc-whole-file-push-overwrites`): под этим файлом стоит
# `safe_site_push.py`, и «доставка целыми файлами стирает чужую правку»
# чинится в одном месте, а не в двух.
create_blob_from_bytes = _root_push.create_blob_from_bytes
build_entries = _root_push.build_entries
guard_overwrite = _root_push.guard_overwrite
divergence_verdict = _root_push.divergence_verdict
rebase_append = _root_push.rebase_append
base_version = _root_push.base_version
get_file_content = _root_push.get_file_content
DivergenceRefused = _root_push.DivergenceRefused
DIVERGENCE_SAFE = _root_push.DIVERGENCE_SAFE
DIVERGENCE_DIVERGED = _root_push.DIVERGENCE_DIVERGED
DIVERGENCE_UNMEASURED = _root_push.DIVERGENCE_UNMEASURED
# Защита общей памяти (ADR-070 п.7) — из того же одного места. Ловля по
# `DivergenceRefused` работала бы и без этих строк (оба отказа — его подклассы),
# но символ, которого в CLI нет, нельзя ни поймать точечно, ни проверить тестом.
# `EntryLossRefused` не был экспортирован с самого начала — тот же недосмотр.
EntryLossRefused = _root_push.EntryLossRefused
UnmeasuredBaseRefused = _root_push.UnmeasuredBaseRefused
is_append_only_doc = _root_push.is_append_only_doc
is_shared_memory_doc = _root_push.is_shared_memory_doc

# Сверка доставленного (карточка `agent-pusher-does-not-verify-what-it-delivered`)
# — тоже ОДНА реализация: под этим CLI стоит `safe_site_push.py`, и «пушер
# отчитался OK о доставке, которую не сверял» нельзя починить в одном пушере.
DeliveryUnverified = _root_push.DeliveryUnverified
verify_sha_delivery = _root_push.verify_sha_delivery
verify_blob_delivery = _root_push.verify_blob_delivery

# Сверка инструмента доставки (карточка `agent-host-pusher-copy-is-stale`) —
# тоже ОДНА реализация: копия пушера в хост-репо отстала на 574 строки и без
# сверки молча доставляла по-старому.
enforce_delivery_toolchain = _root_push.enforce_delivery_toolchain
toolchain_verdict = _root_push.toolchain_verdict
ToolchainMismatch = _root_push.ToolchainMismatch
TOOLCHAIN_FILES = _root_push.TOOLCHAIN_FILES

# Интерлок номеров ADR (карточка `inbox-nomera-adr-stalkivayutsya-dva-raza-za-de`) — тоже
# ОДНА реализация. До 27.08 её здесь не было ВОВСЕ: блок строками жил внутри
# `push_to_github.py::main()`, а этот CLI — drop-in на ту же `batch_push`, и под ним стоит
# `safe_site_push.py`. Замер (сухой прогон, один набор): корневой CLI rc=7 ОТКАЗ, этот —
# rc=0 «DRY OK». Через эту дверь 26.08 уехал ВТОРОЙ `ADR-145`.
enforce_adr_numbers = _root_push.enforce_adr_numbers
AdrNumberCollision = _root_push.AdrNumberCollision
ADR_INTERLOCK_EXIT = _root_push.ADR_INTERLOCK_EXIT
adr_interlock_payload = _root_push.adr_interlock_payload

# Интерлок записи ответа владельца (карточка `inbox-agent-mozhet-napisat-owner-choice-otvet`)
# — по тому же правилу ОДНА реализация. Урок ADR-номеров дословно: блок, живущий строками
# в одном CLI, вторая дверь не исполняет, и через неё уезжает ровно то, что первая
# отклоняла. Под этим CLI стоит `safe_site_push.py`.
enforce_owner_choice_authorship = _root_push.enforce_owner_choice_authorship
OwnerChoiceUnattributed = _root_push.OwnerChoiceUnattributed
OwnerChoiceUnmeasured = _root_push.OwnerChoiceUnmeasured
OWNER_CHOICE_INTERLOCK_EXIT = _root_push.OWNER_CHOICE_INTERLOCK_EXIT
OWNER_CHOICE_UNMEASURED_EXIT = _root_push.OWNER_CHOICE_UNMEASURED_EXIT

# Ворота публикации витрины чисел сайта (ADR-630) — ОДНА реализация читателя (ADR-871).
# Здесь она особенно к месту: именно под этим CLI стоит `safe_site_push.py`, то есть
# витрина уезжает через ЭТУ дверь, и «ворота отказали» против «ворота не ответили»
# решают, звать ли владельца подписывать или сперва разбирать, почему не измерено.
publication_gate_verdict = _root_push.publication_gate_verdict
PUB_GATE_REFUSED = _root_push.PUB_GATE_REFUSED
PUB_GATE_UNMEASURED = _root_push.PUB_GATE_UNMEASURED
PUBLICATION_GATE_EXIT = _root_push.PUBLICATION_GATE_EXIT
PUBLICATION_GATE_UNMEASURED_EXIT = _root_push.PUBLICATION_GATE_UNMEASURED_EXIT

# ВНЕШНИЙ owner-gate сайта (ADR-OWN-2026-07) — та же ОДНА реализация читателя, и по
# той же причине, что у ворот публикации строкой выше: предмет у них ОБЩИЙ (№2 границы
# ADR-285), а под ЭТИМ CLI стоит `safe_site_push.py`, то есть правка сайта уезжает
# через эту дверь. Своей копии ветки здесь больше нет: две дословные копии однажды
# разводят, и 26.08 это уже случилось у интерлока номеров ADR (второй `ADR-145`).
owner_gate_verdict = _root_push.owner_gate_verdict
OWNER_GATE_CLEAN = _root_push.OWNER_GATE_CLEAN
OWNER_GATE_REFUSED = _root_push.OWNER_GATE_REFUSED
OWNER_GATE_UNMEASURED = _root_push.OWNER_GATE_UNMEASURED
OWNER_GATE_UNMEASURED_EXIT = _root_push.OWNER_GATE_UNMEASURED_EXIT

# Интерлок записи изменения (ADR-537) — та же ОДНА реализация: под этим CLI стоит safe_site_push.py.
enforce_change_evidence = _root_push.enforce_change_evidence
ChangeEvidenceMissing = _root_push.ChangeEvidenceMissing
CHANGE_EVIDENCE_EXIT = _root_push.CHANGE_EVIDENCE_EXIT

# Окно мутационного прибора (ADR-772) — та же ОДНА реализация, и по той же причине:
# под этим CLI стоит `safe_site_push.py`, а мутант, уехавший через вторую дверь,
# неотличим от кода. Урок номеров ADR дословно.
enforce_no_delivered_mutant = _root_push.enforce_no_delivered_mutant
mutation_window_verdict = _root_push.mutation_window_verdict
DeliveredMutant = _root_push.DeliveredMutant
MUTATION_WINDOW_EXIT = _root_push.MUTATION_WINDOW_EXIT

# Слепок отправляемых байтов (ADR-774) — та же ОДНА реализация и тот же один
# store: пин живёт на `_root_push`, а этот CLI его ИМПОРТИРУЕТ, поэтому читатель
# байтов внутри `batch_push` видит ровно тот слепок, который снял этот CLI.
# Своего store здесь нет намеренно: два store означали бы, что одна дверь
# сверяет, а другая молчит, — дословно урок номеров ADR (26.08, второй ADR-145).
pin_delivery_bytes = _root_push.pin_delivery_bytes
pin_relocated_records = _root_push.pin_relocated_records
read_delivery_bytes = _root_push.read_delivery_bytes
read_delivery_mode = _root_push.read_delivery_mode
delivery_pin_summary = _root_push.delivery_pin_summary
delivery_mode_summary = _root_push.delivery_mode_summary
reset_delivery_pin = _root_push.reset_delivery_pin
DeliveryBytesDrifted = _root_push.DeliveryBytesDrifted
DeliveryModeDrifted = _root_push.DeliveryModeDrifted
BYTES_DRIFT_EXIT = _root_push.BYTES_DRIFT_EXIT

# Третья ось того же пина (ADR-886) — «а эти байты вообще Python». Та же ОДНА
# реализация и тот же один store, по той же причине: своя копия гейта означала
# бы, что одна дверь отказывает, а вторая молча везёт файл, который не
# разбирается интерпретатором. Авария 01.11 (f4612d8e9) приехала через ПЕРВУЮ
# дверь — и ровно поэтому вторая не вправе её пропустить.
enforce_delivery_compiles = _root_push.enforce_delivery_compiles
delivery_syntax_summary = _root_push.delivery_syntax_summary
DeliveredBytesAreNotPython = _root_push.DeliveredBytesAreNotPython
NOT_PYTHON_EXIT = _root_push.NOT_PYTHON_EXIT

# Четвёртая ось того же пина (ADR-889) — «а эта строка реестра является
# ЗАГОЛОВКОМ». Та же ОДНА реализация и тот же один store, по той же причине:
# своя копия означала бы, что одна дверь отказывает, а вторая молча везёт
# толстую строку, которая покрасит `test_adr_index_titles` на `main`. Замер:
# из 38 строк, добавленных после ADR-840, ЧЕТЫРЕ были толстыми при добавлении.
enforce_delivery_adr_titles = _root_push.enforce_delivery_adr_titles
delivery_adr_title_summary = _root_push.delivery_adr_title_summary
DeliveredAdrTitleIsFat = _root_push.DeliveredAdrTitleIsFat
FAT_ADR_TITLE_EXIT = _root_push.FAT_ADR_TITLE_EXIT
ADR_REGISTER_REL = _root_push.ADR_REGISTER_REL

# Десятая дверь семейства (ADR-1060) — «назовёт ли доска очереди уезжающую
# карточку». Та же ОДНА реализация и тот же один store, по той же причине, что у
# соседей: своя копия означала бы, что одна дверь отказывает, а вторая молча
# везёт карточку, которой на `_BOARD.md` нет строки, — то есть красит
# `test_tracker_board_matches_cards` на `main`. Замер: из 400 вершин `origin/main`,
# трогавших карточки, 47 несли карточку без строки на доске.
enforce_delivery_board_row = _root_push.enforce_delivery_board_row
delivery_board_row_summary = _root_push.delivery_board_row_summary
board_after_delivery = _root_push.board_after_delivery
DeliveredCardHasNoBoardRow = _root_push.DeliveredCardHasNoBoardRow
CARDLESS_BOARD_EXIT = _root_push.CARDLESS_BOARD_EXIT
BOARD_REL = _root_push.BOARD_REL
# ⚠️ ОСЬ 2 той же двери (ADR-1062) ввозилась НЕ ВСЯ, и это измерено на чистом
# `origin/main` (цикл #1217): `except DeliveredCardBoardStatusDiffers` на строке
# ниже ссылался на имя, которого в этом модуле НЕТ — звёздного импорта тут нет.
# То есть ровно в тот миг, когда ось 2 отказывает, батч поднимал `NameError`
# ВМЕСТО отказа: трассировка вместо названной причины и код возврата 1 вместо 18,
# а читатель кода не узнавал о доске ничего. Половина починки, оставившая второй
# сайт, — знакомый класс; соседнее имя (`DeliveredCardHasNoBoardRow`) ввезено было.
DeliveredCardBoardStatusDiffers = _root_push.DeliveredCardBoardStatusDiffers
STALE_BOARD_STATUS_EXIT = _root_push.STALE_BOARD_STATUS_EXIT

# Одиннадцатая дверь семейства (ADR-1073) — «назовёт ли перепись аналитики
# уезжающий НОВЫЙ модуль». Та же ОДНА реализация и по той же причине: своя копия
# означала бы, что батч молча везёт модуль, которого `_untiered_census.py` не
# называет, то есть красит `test_untiered_census` на `main`. Замер: из 31 вершины
# `origin/main`, добавившей публичный модуль аналитики, перепись не называла
# добавленный модуль у 31 — включая ВСЕ ТРИ, что генератор звали.
enforce_delivery_census_names = _root_push.enforce_delivery_census_names
delivery_census_name_summary = _root_push.delivery_census_name_summary
census_after_delivery = _root_push.census_after_delivery
DeliveredModuleIsNotInTheCensus = _root_push.DeliveredModuleIsNotInTheCensus
UNCENSUSED_MODULE_EXIT = _root_push.UNCENSUSED_MODULE_EXIT
CENSUS_REL = _root_push.CENSUS_REL

# Тринадцатая дверь семейства (ADR-1112) — «РАСТИТ ли доставка долг чтений
# `origin/<ветка>`, чья свежесть не доказана». Та же ОДНА реализация и по той же
# причине, что у соседей: своя копия означала бы, что одна дверь отказывает, а
# вторая молча везёт зов, который покраснит `test_python_git_ref_provenance` на
# `main`. Замер 26.11: база заморожена 22.09, предмет на `origin/main` вырос с 50
# личностей до 80 (неразобранных 6 → 18), сторож красен четырьмя именами с 17.11.
# ⚠️ Имена ввозятся ВСЕ, какие упомянуты ниже в `except`: урок цикла #1217 —
# `except <Имя>`, которого в модуле нет, превращает отказ в `NameError`, то есть
# ровно в миг находки даёт код 1 вместо кода двери.
enforce_delivery_ref_provenance = _root_push.enforce_delivery_ref_provenance
delivery_ref_provenance_summary = _root_push.delivery_ref_provenance_summary
provenance_baseline_after_delivery = _root_push.provenance_baseline_after_delivery
origin_python_shadow = _root_push.origin_python_shadow
origin_tip_sha = _root_push.origin_tip_sha
DeliveryGrowsUngatedRefReads = _root_push.DeliveryGrowsUngatedRefReads
UNGATED_REF_READ_EXIT = _root_push.UNGATED_REF_READ_EXIT
PROVENANCE_BASELINE_REL = _root_push.PROVENANCE_BASELINE_REL
PROVENANCE_PROBER_REL = _root_push.PROVENANCE_PROBER_REL

# Четырнадцатая дверь семейства (ADR-1126) — «ДОБАВЛЯЕТ ли доставка претензию о
# прогоне CI, не называющую свой прогон». Та же ОДНА реализация и по той же
# причине, что у соседей: своя копия означала бы, что одна дверь отказывает, а
# вторая молча везёт безличную претензию в `docs/journal` — то есть класс
# ADR-1124/1125 возвращается через вторую дверь доставки целиком.
# ⚠️ Имена ввозятся ВСЕ, какие упомянуты ниже в `except` и в вызове: урок цикла
# #1217 — `except <Имя>`, которого в модуле нет, превращает отказ в `NameError`,
# то есть ровно в миг находки даёт код 1 вместо кода двери.
enforce_delivery_ci_claim_identity = _root_push.enforce_delivery_ci_claim_identity
delivery_ci_claim_summary = _root_push.delivery_ci_claim_summary
ci_claim_carrier_of = _root_push.ci_claim_carrier_of
DeliveryGrowsUnfalsifiableCiClaims = _root_push.DeliveryGrowsUnfalsifiableCiClaims
CI_CLAIM_IDENTITY_EXIT = _root_push.CI_CLAIM_IDENTITY_EXIT
CI_CLAIM_PROBER_REL = _root_push.CI_CLAIM_PROBER_REL

# Пятнадцатая дверь семейства (ADR-1220) — «ОДНОЗНАЧЕН ли живой заказ тетради,
# который оставит этот пуш». Та же ОДНА реализация и по той же причине, что у
# соседей: своя копия означала бы, что одна дверь отказывает, а вторая молча
# везёт двойника заголовка, и следующий цикл не узнает, какой заказ читать.
# ⚠️ Имена ввозятся ВСЕ, какие упомянуты ниже в `except` и в вызове: урок цикла
# #1217 — `except <Имя>`, которого в модуле нет, превращает отказ в `NameError`,
# то есть ровно в миг находки даёт код 1 вместо кода двери.
enforce_delivery_order_heading_unique = \
    _root_push.enforce_delivery_order_heading_unique
delivery_order_heading_summary = _root_push.delivery_order_heading_summary
card_on_origin = _root_push.card_on_origin
cards_on_origin = _root_push.cards_on_origin
DeliveryGrowsAmbiguousOrderHeadings = \
    _root_push.DeliveryGrowsAmbiguousOrderHeadings
ORDER_HEADING_AMBIGUITY_EXIT = _root_push.ORDER_HEADING_AMBIGUITY_EXIT
ORDER_CENSUS_REL = _root_push.ORDER_CENSUS_REL

# Шестнадцатая дверь — «не растит ли этот пуш заглушку в позиции
# доказательства» (ADR-1239) — та же ОДНА реализация и тот же порядок, что у
# соседей: своя копия означала бы, что одна дверь отказывает, а вторая молча
# везёт заглушку, и следующий цикл читает её как ответ.
# ⚠️ Имена ввозятся ВСЕ, какие упомянуты ниже в `except` и в вызове (урок #1217).
enforce_delivery_no_evidence_placeholder = \
    _root_push.enforce_delivery_no_evidence_placeholder
delivery_evidence_placeholder_summary = \
    _root_push.delivery_evidence_placeholder_summary
DeliveryGrowsEvidencePlaceholders = \
    _root_push.DeliveryGrowsEvidencePlaceholders
EVIDENCE_PLACEHOLDER_EXIT = _root_push.EVIDENCE_PLACEHOLDER_EXIT
EVIDENCE_PLACEHOLDER_DOOR_REL = _root_push.EVIDENCE_PLACEHOLDER_DOOR_REL

# Семнадцатая ОСЬ того же вопроса — «не растит ли этот пуш заглушку ВНУТРИ
# ПРОЗЫ» (ADR-1283) — та же ОДНА реализация и тот же порядок, что у соседей:
# своя копия означала бы, что одна дверь отказывает, а вторая молча везёт имя,
# которое следующий цикл прочтёт как замер.
# ⚠️ Имена ввозятся ВСЕ, какие упомянуты ниже в `except` и в вызове (урок #1217).
enforce_delivery_no_prose_placeholder = \
    _root_push.enforce_delivery_no_prose_placeholder
delivery_prose_placeholder_summary = \
    _root_push.delivery_prose_placeholder_summary
DeliveryGrowsProsePlaceholders = _root_push.DeliveryGrowsProsePlaceholders
PROSE_PLACEHOLDER_EXIT = _root_push.PROSE_PLACEHOLDER_EXIT
PROSE_CENSUS_REL = _root_push.PROSE_CENSUS_REL

# Семнадцатая дверь — «не обрывает ли этот пуш цепь преемников тетради»
# (ADR-1243) — та же ОДНА реализация и тот же порядок, что у соседей: своя
# копия означала бы, что одна дверь отказывает, а вторая молча везёт тетрадь,
# в которой следующий цикл не найдёт, что ему делать.
# ⚠️ Имена ввозятся ВСЕ, какие упомянуты ниже в `except` и в вызове (урок #1217).
enforce_delivery_order_successor_exists = \
    _root_push.enforce_delivery_order_successor_exists
delivery_order_successor_summary = \
    _root_push.delivery_order_successor_summary
DeliveryGrowsDanglingSuccessors = \
    _root_push.DeliveryGrowsDanglingSuccessors
DANGLING_SUCCESSOR_EXIT = _root_push.DANGLING_SUCCESSOR_EXIT
SUCCESSOR_CENSUS_REL = _root_push.SUCCESSOR_CENSUS_REL

# Двадцать первая дверь — «не ведёт ли ссылка ВПЕРЁД из архива в пустоту»
# (ADR-1330) — та же ОДНА реализация и тот же порядок, что у соседей: своя
# копия означала бы, что одна дверь отказывает, а вторая молча везёт
# наполовину доставленную ротацию, и следующий цикл идёт по ссылке в пустоту.
# ⚠️ Имена ввозятся ВСЕ, какие упомянуты ниже в `except` и в вызове (урок #1217).
enforce_delivery_archive_forward_reference = \
    _root_push.enforce_delivery_archive_forward_reference
delivery_archive_forward_summary = \
    _root_push.delivery_archive_forward_summary
DeliveryGrowsArchiveForwardRefs = \
    _root_push.DeliveryGrowsArchiveForwardRefs
ARCHIVE_FORWARD_EXIT = _root_push.ARCHIVE_FORWARD_EXIT
ARCHIVE_FORWARD_CENSUS_REL = _root_push.ARCHIVE_FORWARD_CENSUS_REL

# Дверь «дерево, из которого читаются байты, НАЗВАНО» (ADR-796) — та же ОДНА
# реализация и то же согласие на модуле канона. Своей копии здесь нет по той же
# причине, что у пина: две копии означали бы, что одна дверь отказывает, а
# вторая молча везёт байты прод-дерева.
resolve_delivery_path = _root_push.resolve_delivery_path
declare_prod_root_relative = _root_push.declare_prod_root_relative
AmbiguousDeliveryTree = _root_push.AmbiguousDeliveryTree
DELIVERY_TREE_EXIT = _root_push.DELIVERY_TREE_EXIT


def main():
    parser = argparse.ArgumentParser(
        description="BATCHED пуш: N файлов = 1 коммит = 1 CF build (Git Data API)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("files_pos", nargs="*", metavar="FILE", help="Файлы (positional)")
    parser.add_argument("--file", help="Один файл (совместимость)")
    parser.add_argument("--files", nargs="+", help="Несколько файлов")
    parser.add_argument("--message", "-m", default=None, help="Commit message")
    parser.add_argument("--repo", default=REPO, help=f"Репо (default: {REPO})")
    parser.add_argument("--branch", default="main", help="Ветка (default: main)")
    parser.add_argument("--dry-run", action="store_true", help="Шаги 1-2 + что закоммитили бы (без записи)")
    parser.add_argument("--pat", help="GitHub PAT (переопределяет Keychain/env/файл)")
    parser.add_argument("--allow-overwrite", action="store_true",
                        help="ОСОЗНАННО стереть правку, появившуюся на remote после нашей базы")
    parser.add_argument("--allow-toolchain-mismatch", action="store_true",
                        help="ОСОЗНАННО пушить инструментом, который разошёлся с копией в дереве "
                             "отправляемых файлов")
    parser.add_argument("--allow-owner-choice-write", action="store_true",
                        help="ОСОЗНАННО доставить карточку, ставящую owner_choice без единого "
                             "признака авторства (по умолчанию такой пуш отклоняется)")
    parser.add_argument("--allow-adr-collision", action="store_true",
                        help="ОСОЗНАННО доставить решение под номером, уже занятым на origin, "
                             "или вне реестра INDEX.md (по умолчанию такой пуш отклоняется)")
    parser.add_argument("--allow-open-mutation-window", action="store_true",
                        help="ОСОЗНАННО доставить файл из дерева, где открыто окно "
                             "мутационного прибора (по умолчанию такой пуш отклоняется)")
    parser.add_argument("--allow-bytes-drift", action="store_true",
                        help="ОСОЗНАННО доставить байты, разошедшиеся со слепком, "
                             "снятым в момент решения «отправляю это» (по умолчанию "
                             "такой пуш отклоняется)")
    parser.add_argument("--allow-not-python", action="store_true",
                        help="ОСОЗНАННО доставить *.py, который НЕ РАЗБИРАЕТСЯ "
                             "интерпретатором (по умолчанию такой пуш отклоняется)")
    parser.add_argument("--allow-fat-adr-title", action="store_true",
                        help="ОСОЗНАННО доставить реестр решений с колонкой "
                             "«Заголовок» длиннее предела (по умолчанию такой пуш "
                             "отклоняется; починка — `adr_number.py titles --write`)")
    parser.add_argument("--allow-stale-board-status", action="store_true",
                        help="ОСОЗНАННО доставить карточку трекера, о которой доска "
                             "`_BOARD.md` несёт ДРУГОЙ статус (ось 2, ADR-1062; "
                             "починка — `build_tracker_board.py` + доска в наборе)")
    parser.add_argument("--allow-cardless-board", action="store_true",
                        help="ОСОЗНАННО доставить карточку трекера, которую доска "
                             "`_BOARD.md` не называет (по умолчанию такой пуш "
                             "отклоняется; починка — `build_tracker_board.py` + "
                             "доска в наборе)")
    parser.add_argument("--allow-uncensused-module", action="store_true",
                        help="ОСОЗНАННО доставить НОВЫЙ публичный модуль "
                             "`spa_core/analytics/`, которого перепись "
                             "`_untiered_census.py` не называет (по умолчанию "
                             "такой пуш отклоняется; починка — "
                             "`audit_untiered_analytics.py --emit-markup` + "
                             "перепись в наборе)")
    parser.add_argument("--allow-ungated-ref-read", action="store_true",
                        help="ОСОЗНАННО доставить `*.py`, добавляющий чтение "
                             "`origin/<ветка>`, свежесть которой не доказана "
                             "(по умолчанию такой пуш отклоняется: он растит "
                             "предмет храповика ADR-362; давний долг отказа не "
                             "вызывает)")
    parser.add_argument("--allow-unfalsifiable-ci-claim", action="store_true",
                        help="ОСОЗНАННО доставить файл носителя (карточка "
                             "трекера, `docs/journal/*.md`), добавляющий "
                             "претензию о прогоне CI без номера прогона; по "
                             "умолчанию такой пуш ОТКЛОНЯЕТСЯ (ADR-1124/1125), "
                             "давний долг отказа не вызывает")
    parser.add_argument("--allow-colliding-order-heading", action="store_true",
                        help="ОСОЗНАННО доставить карточку-тетрадь, у которой "
                             "ДВА РАЗНЫХ тела лежат под ОДНИМ заголовком "
                             "живого заказа; по умолчанию такой пуш "
                             "ОТКЛОНЯЕТСЯ (ADR-1220), давний двойник отказа "
                             "не вызывает")
    parser.add_argument("--allow-prose-placeholder", action="store_true",
                        help="ОСОЗНАННО доставить страницу `*.md`, которая "
                             "ДОБАВЛЯЕТ заглушку ВНУТРИ ПРОЗЫ; по "
                             "умолчанию такой пуш ОТКЛОНЯЕТСЯ (ADR-1283), "
                             "давний предмет отказа не вызывает")
    parser.add_argument("--allow-evidence-placeholder", action="store_true",
                        help="ОСОЗНАННО доставить страницу `*.md`, которая "
                             "ДОБАВЛЯЕТ токен-заглушку в позицию "
                             "доказательства; по умолчанию такой пуш "
                             "ОТКЛОНЯЕТСЯ (ADR-1239), давняя заглушка отказа "
                             "не вызывает")
    parser.add_argument("--allow-dangling-successor", action="store_true",
                        help="ОСОЗНАННО доставить карточку-тетрадь, в которой "
                             "заглушка ссылается на преемника, которого НЕТ, "
                             "либо которая остаётся БЕЗ ЕДИНОГО живого "
                             "заказа; по умолчанию такой пуш ОТКЛОНЯЕТСЯ "
                             "(ADR-1243), давний обрыв отказа не вызывает")
    parser.add_argument("--allow-archive-forward-ref", action="store_true",
                        help="ОСОЗНАННО доставить страницу, у которой ссылка "
                             "ВПЕРЁД из архива ведёт в пустоту либо по "
                             "неверному адресу; по умолчанию такой пуш "
                             "ОТКЛОНЯЕТСЯ (ADR-1330), давняя находка отказа "
                             "не вызывает")
    parser.add_argument("--archive-forward-scope", default=None,
                        help="ОХВАТ ПРЕДМЕТА двадцать первой двери "
                             "(ADR-1332): образцы через запятую. Умолчание — "
                             "ИЗМЕРЕННАЯ поверхность (ВЫБОР ПЕЧАТАЕТСЯ). "
                             "Рычаг объявлен и у ЭТОЙ двери: вход, которого "
                             "нет у batch-CLI, означал бы, что два пути "
                             "доставки судят РАЗНЫЕ множества страниц")
    parser.add_argument("--allow-prod-root-relative", action="store_true",
                        help="ОСОЗНАННО читать ОТНОСИТЕЛЬНЫЕ пути от ПРОД-дерева, даже "
                             "когда позвали из другого дерева; по умолчанию такой путь "
                             "ОТКЛОНЯЕТСЯ с печатью всех кандидатов (ADR-796)")
    args = parser.parse_args()

    allow_overwrite = bool(args.allow_overwrite) or \
        os.environ.get("SPA_PUSH_ALLOW_OVERWRITE") == "1"
    allow_toolchain = bool(args.allow_toolchain_mismatch) or \
        os.environ.get("SPA_PUSH_ALLOW_TOOLCHAIN_MISMATCH") == "1"
    allow_adr = bool(args.allow_adr_collision) or \
        os.environ.get("SPA_PUSH_ALLOW_ADR_COLLISION") == "1"
    allow_owner_choice = bool(args.allow_owner_choice_write) or \
        os.environ.get("SPA_PUSH_ALLOW_OWNER_CHOICE_WRITE") == "1"

    all_files: list = []
    if args.files_pos:
        all_files.extend(args.files_pos)
    if args.file:
        all_files.append(args.file)
    if args.files:
        all_files.extend(args.files)

    if not all_files:
        parser.error("Укажи файлы (positional) или --file / --files")

    message = args.message or f"chore: batch push {len(all_files)} file(s) in one commit"

    # ── СЛЕПОК ОТПРАВЛЯЕМЫХ БАЙТОВ (ADR-774) — ПЕРВЫМ, до ВСЕХ гейтов ───────
    # Тот же вызов и тот же порядок, что в `push_to_github.py::main()`:
    # слепок, снятый ПОСЛЕ гейта, оставил бы этому гейту своё окно.
    allow_bytes_drift = bool(getattr(args, "allow_bytes_drift", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_BYTES_DRIFT") == "1"
    # Дерево-источник объявляется ДО пина: пин спрашивает БАЙТЫ и обязан уже
    # знать, байты какого файла берёт (ADR-796).
    declare_prod_root_relative(
        bool(getattr(args, "allow_prod_root_relative", False))
        or os.environ.get("SPA_PUSH_ALLOW_PROD_ROOT_RELATIVE") == "1")
    try:
        pin_delivery_bytes(all_files, allow_drift=allow_bytes_drift)
    except AmbiguousDeliveryTree as e:
        print(f"\nОТКАЗ (дерево доставки не названо): {e}", file=sys.stderr)
        sys.exit(DELIVERY_TREE_EXIT)

    # ── СЛЕПОК ПЕРЕНОСА (ADR-1066) — сразу за пином байтов ───────────────────
    # Порядок не вкусовой: архив читается ЕДИНСТВЕННОЙ дверью
    # `read_delivery_bytes`, а она сверяет прочитанное со слепком, то есть до
    # пина отвечать ещё нечем. Зовётся ОБЕИМИ дверями доставки и в `--dry-run`:
    # превью обязано показывать тот же перенос и тот же отказ, что настоящий
    # пуш. Реализация одна, дверей две.
    pin_relocated_records(all_files)

    # ── А ЭТИ БАЙТЫ ВООБЩЕ PYTHON? (ADR-886) — тот же вызов и тот же порядок ──
    # Сразу за пином и ДО всех прочих гейтов: смысла у неразбираемых байтов нет,
    # поэтому вопрос «являются ли они кодом» стоит раньше любого вопроса о том,
    # что этот код делает. Реализация одна, дверей две.
    allow_not_python = bool(getattr(args, "allow_not_python", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_NOT_PYTHON") == "1"
    try:
        enforce_delivery_compiles(all_files, allow=allow_not_python)
    except DeliveredBytesAreNotPython as e:
        print(f"\nОТКАЗ (уезжающее не является Python): {e}", file=sys.stderr)
        sys.exit(NOT_PYTHON_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── СВЕРКА ИНСТРУМЕНТА ДОСТАВКИ (карточка `agent-host-pusher-copy-is-stale`) ──
    # Реализация — одна, в каноническом модуле; здесь только вызов. Про `__file__`:
    # сверять надо дерево ЗАПУЩЕННОГО batch-CLI, а не канонического модуля,
    # который он загрузил (они всегда рядом, но подмена в тестах не должна врать).
    try:
        enforce_delivery_toolchain(all_files, allow=allow_toolchain, runner_file=__file__)
    except ToolchainMismatch:
        sys.exit(5)

    # ── ОКНО МУТАЦИОННОГО ПРИБОРА (ADR-772) — тот же вызов, что и в push_to_github.py ──
    # Реализация одна, дверей две. `runner_file` — дерево ЗАПУЩЕННОГО CLI: читатель окна
    # берётся рядом с ним, а не рядом с модулем, который он загрузил.
    allow_open_window = bool(getattr(args, "allow_open_mutation_window", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_OPEN_MUTATION_WINDOW") == "1"
    try:
        enforce_no_delivered_mutant(all_files, allow=allow_open_window,
                                    runner_file=__file__)
    except DeliveredMutant:
        sys.exit(MUTATION_WINDOW_EXIT)

    # ── ИНТЕРЛОК НОМЕРОВ ADR — до сети, для ЛЮБОГО контекста ─────────────────────
    # Тот же вызов, что и в push_to_github.py: реализация одна, дверей две. Про
    # `runner_file`: сторож `scripts/adr_number.py` берётся рядом с ЗАПУЩЕННЫМ CLI,
    # а не рядом с модулем, который он загрузил, — иначе подмена в тестах врала бы.
    try:
        enforce_adr_numbers(all_files, allow=allow_adr, runner_file=__file__)
    except AdrNumberCollision:
        sys.exit(ADR_INTERLOCK_EXIT)

    # ── КОЛОНКА «ЗАГОЛОВОК» РЕЕСТРА (ADR-889) — тот же вызов и тот же порядок ──
    # Сразу за интерлоком номеров: оба гейта судят ОДИН файл INDEX.md, а вопросы
    # у них разные («номер свободен» против «вторая ячейка есть ЗАГОЛОВОК»), и
    # первый о длине не знает ничего. Реализация одна, дверей две.
    allow_fat_title = bool(getattr(args, "allow_fat_adr_title", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_FAT_ADR_TITLE") == "1"
    try:
        enforce_delivery_adr_titles(all_files, allow=allow_fat_title,
                                    runner_file=__file__)
    except DeliveredAdrTitleIsFat as e:
        print(f"\nОТКАЗ (заголовок строки реестра длиннее предела): {e}",
              file=sys.stderr)
        sys.exit(FAT_ADR_TITLE_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── СТРОКА ДОСКИ ОЧЕРЕДИ (ADR-1060) — тот же вызов и тот же порядок ───────
    # Сразу за колонкой реестра: оба гейта судят ПРОИЗВОДНЫЙ ИНДЕКС, который
    # читает человек, и вопросы у них разные. Реализация одна, дверей две.
    allow_cardless_board = bool(getattr(args, "allow_cardless_board", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_CARDLESS_BOARD") == "1"
    allow_stale_board_status = bool(
        getattr(args, "allow_stale_board_status", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_STALE_BOARD_STATUS") == "1"
    try:
        enforce_delivery_board_row(all_files, allow=allow_cardless_board,
                                   runner_file=__file__,
                                   allow_stale_status=allow_stale_board_status)
    except DeliveredCardHasNoBoardRow as e:
        print(f"\nОТКАЗ (доска не называет уезжающую карточку): {e}",
              file=sys.stderr)
        sys.exit(CARDLESS_BOARD_EXIT)
    except DeliveredCardBoardStatusDiffers as e:
        print(f"\nОТКАЗ (доска несёт о уезжающей карточке другой статус): {e}",
              file=sys.stderr)
        sys.exit(STALE_BOARD_STATUS_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── ИМЯ В ПЕРЕПИСИ АНАЛИТИКИ (ADR-1073) — тот же вызов и тот же порядок ───
    # Сразу за строкой доски: третий сосед того же рода, но спрашивает он
    # производную ПЕРЕПИСЬ, а не индекс для человека. Реализация одна, дверей две.
    allow_uncensused_module = bool(
        getattr(args, "allow_uncensused_module", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_UNCENSUSED_MODULE") == "1"
    try:
        enforce_delivery_census_names(all_files, allow=allow_uncensused_module,
                                      runner_file=__file__)
    except DeliveredModuleIsNotInTheCensus as e:
        print(f"\nОТКАЗ (перепись не называет уезжающий модуль): {e}",
              file=sys.stderr)
        sys.exit(UNCENSUSED_MODULE_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── РАСТИТ ЛИ ДОСТАВКА ДОЛГ НЕПРОВЕРЕННЫХ ЧТЕНИЙ ССЫЛКИ (ADR-1112) ──────────
    # Тот же вызов и тот же порядок, что в push_to_github.py: реализация одна,
    # дверей две. Спрашивается СВЕЖЕСТЬ ссылки, которую читает уезжающий код, а
    # не индекс и не перепись — соседи о ней не знают ничего.
    allow_ungated_ref_read = bool(
        getattr(args, "allow_ungated_ref_read", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_UNGATED_REF_READ") == "1"
    try:
        enforce_delivery_ref_provenance(all_files,
                                        allow=allow_ungated_ref_read,
                                        runner_file=__file__)
    except DeliveryGrowsUngatedRefReads as e:
        print(f"\nОТКАЗ (доставка растит долг непроверенных чтений): {e}",
              file=sys.stderr)
        sys.exit(UNGATED_REF_READ_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── ДОБАВЛЯЕТ ЛИ ДОСТАВКА ПРЕТЕНЗИЮ О CI БЕЗ СВОЕГО ПРОГОНА (ADR-1126) ──────
    # Тот же вызов и тот же порядок, что в push_to_github.py: реализация одна,
    # дверей две. Спрашивается уезжающий ТЕКСТ носителя, а не байты кода —
    # соседи о нём не знают ничего.
    allow_unfalsifiable_ci_claim = bool(
        getattr(args, "allow_unfalsifiable_ci_claim", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_UNFALSIFIABLE_CI_CLAIM") == "1"
    try:
        enforce_delivery_ci_claim_identity(
            all_files, allow=allow_unfalsifiable_ci_claim,
            runner_file=__file__)
    except DeliveryGrowsUnfalsifiableCiClaims as e:
        print(f"\nОТКАЗ (претензия о прогоне CI без своей личности): {e}",
              file=sys.stderr)
        sys.exit(CI_CLAIM_IDENTITY_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── ОДНОЗНАЧЕН ЛИ ЖИВОЙ ЗАКАЗ ТЕТРАДИ, КОТОРЫЙ ОСТАВИТ ЭТОТ ПУШ (ADR-1220) ──
    # Тот же вызов и тот же порядок, что в push_to_github.py: реализация одна,
    # дверей две. Спрашивается ОДНОЗНАЧНОСТЬ заголовка живого заказа, а не
    # потеря раздела и не байты кода — соседи о ней не знают ничего, а СЧЁТ
    # заголовков 09.12 отвечал `5 = 5` на свежем двойнике.
    allow_colliding_order = bool(
        getattr(args, "allow_colliding_order_heading", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_COLLIDING_ORDER_HEADING") == "1"
    try:
        enforce_delivery_order_heading_unique(
            all_files, allow=allow_colliding_order, runner_file=__file__)
    except DeliveryGrowsAmbiguousOrderHeadings as e:
        print(f"\nОТКАЗ (доставка делает живой заказ неоднозначным): {e}",
              file=sys.stderr)
        sys.exit(ORDER_HEADING_AMBIGUITY_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── НЕ РАСТИТ ЛИ ЭТОТ ПУШ ЗАГЛУШКИ В ПОЗИЦИИ ДОКАЗАТЕЛЬСТВА (ADR-1239) ────
    # Тот же вызов и тот же порядок, что в push_to_github.py: реализация одна,
    # дверей две. Спрашивается, есть ли в блоке улики сама улика, — соседи о
    # ней не знают ничего: пин сверил бы заглушку с ней же, а потеря раздела
    # молчит, потому что заглушка ЗАПОЛНЯЕТ, а не убирает.
    allow_evidence_placeholder = bool(
        getattr(args, "allow_evidence_placeholder", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_EVIDENCE_PLACEHOLDER") == "1"
    try:
        enforce_delivery_no_evidence_placeholder(
            all_files, allow=allow_evidence_placeholder, runner_file=__file__)
    except DeliveryGrowsEvidencePlaceholders as e:
        print(f"\nОТКАЗ (доставка растит заглушку в позиции доказательства): "
              f"{e}", file=sys.stderr)
        sys.exit(EVIDENCE_PLACEHOLDER_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── НЕ РАСТИТ ЛИ ЭТОТ ПУШ ЗАГЛУШКУ ВНУТРИ ПРОЗЫ (ADR-1283) ───────────────
    # Тот же вызов и тот же порядок, что в push_to_github.py: реализация одна,
    # дверей две. Спрашивается ПРОВЕНАНС имени в позиции доказательства —
    # шестнадцатая ось о нём не знает ничего: она судит строку, ВСЮ состоящую
    # из токена, и 15.12 вышла кодом 0 на подстановочной переменной в прозе.
    allow_prose_placeholder = bool(
        getattr(args, "allow_prose_placeholder", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_PROSE_PLACEHOLDER") == "1"
    try:
        enforce_delivery_no_prose_placeholder(
            all_files, allow=allow_prose_placeholder, runner_file=__file__)
    except DeliveryGrowsProsePlaceholders as e:
        print(f"\nОТКАЗ (доставка растит заглушку внутри прозы): {e}",
              file=sys.stderr)
        sys.exit(PROSE_PLACEHOLDER_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── НЕ ОБРЫВАЕТ ЛИ ЭТОТ ПУШ ЦЕПЬ ПРЕЕМНИКОВ ТЕТРАДИ (ADR-1243) ───────────
    # Тот же вызов и тот же порядок, что в push_to_github.py: реализация одна,
    # дверей две. Спрашивается СУЩЕСТВОВАНИЕ АДРЕСАТА ССЫЛКИ — прибор ADR-1220
    # о нём не знает ничего: он судит КРАТНОСТЬ и ТЕЛО, и 10.12 вышел кодом 0,
    # когда карточка уехала без единого живого заказа.
    allow_dangling_successor = bool(
        getattr(args, "allow_dangling_successor", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_DANGLING_SUCCESSOR") == "1"
    try:
        enforce_delivery_order_successor_exists(
            all_files, allow=allow_dangling_successor, runner_file=__file__)
    except DeliveryGrowsDanglingSuccessors as e:
        print(f"\nОТКАЗ (доставка обрывает цепь преемников тетради): {e}",
              file=sys.stderr)
        sys.exit(DANGLING_SUCCESSOR_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── НЕ ВЕДЁТ ЛИ ССЫЛКА ВПЕРЁД ИЗ АРХИВА В ПУСТОТУ (ADR-1330) ─────────────
    # Тот же вызов и тот же порядок, что в push_to_github.py: реализация одна,
    # дверей две. Направление ОБРАТНОЕ соседу выше — претензия живёт В АРХИВЕ,
    # а её адресат в ТЕТРАДИ, и потому ни один сосед её не видит.
    allow_archive_forward_ref = bool(
        getattr(args, "allow_archive_forward_ref", False)) or \
        os.environ.get("SPA_PUSH_ALLOW_ARCHIVE_FORWARD_REF") == "1"
    try:
        enforce_delivery_archive_forward_reference(
            all_files, allow=allow_archive_forward_ref, runner_file=__file__,
            scope=getattr(args, "archive_forward_scope", None)
            or os.environ.get("SPA_PUSH_ARCHIVE_FORWARD_SCOPE") or None)
    except DeliveryGrowsArchiveForwardRefs as e:
        print(f"\nОТКАЗ (доставка растит ссылку вперёд в пустоту): {e}",
              file=sys.stderr)
        sys.exit(ARCHIVE_FORWARD_EXIT)
    except DeliveryBytesDrifted as e:
        print(f"\nОТКАЗ (байты разошлись со слепком): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)

    # ── ИНТЕРЛОК ЗАПИСИ ОТВЕТА ВЛАДЕЛЬЦА — тот же вызов, что и в push_to_github.py ──
    # Реализация одна, дверей две. `runner_file` — дерево ЗАПУЩЕННОГО CLI, а не модуля,
    # который он загрузил: сторож берётся рядом с ним.
    try:
        enforce_owner_choice_authorship(all_files, allow=allow_owner_choice,
                                        runner_file=__file__)
    except OwnerChoiceUnmeasured:
        # ПЕРВЫМ, потому что это ПОДКЛАСС (ADR-871) — порядок here тот же, что в
        # push_to_github.py::main, и по той же причине.
        sys.exit(OWNER_CHOICE_UNMEASURED_EXIT)
    except OwnerChoiceUnattributed:
        sys.exit(OWNER_CHOICE_INTERLOCK_EXIT)

    # ── ИНТЕРЛОК ЗАПИСИ ИЗМЕНЕНИЯ (ADR-537) — тот же вызов, что и в push_to_github.py ──
    allow_ce_unmeasured = os.environ.get("SPA_PUSH_ALLOW_CHANGE_EVIDENCE_UNMEASURED") == "1"
    try:
        enforce_change_evidence(all_files, message, allow_unmeasured=allow_ce_unmeasured,
                                runner_file=__file__)
    except ChangeEvidenceMissing:
        sys.exit(CHANGE_EVIDENCE_EXIT)

    # ── OWNER-GATE INTERLOCK (ADR-OWN-2026-07) — autonomous context ONLY ──────────
    # Same guard as push_to_github.py: in the autonomous orchestrator (SPA_AUTONOMOUS=1)
    # any landing/ push MUST have passed the owner-gate guard via safe_site_push.py
    # (SPA_SITE_PUSH_VERIFIED=1). Otherwise re-run the guard and FAIL CLOSED.
    # ── PUBLICATION GATE (ADR-630) — ANY context: the shelf of public numbers never leaves unverified.
    #    safe_site_push.py runs the same gate and marks SPA_SITE_PUSH_VERIFIED=1; a direct push is checked here.
    # Своей КОПИИ этой ветки здесь больше нет (ADR-871): читатель ворот публикации один
    # на оба CLI — `_root_push.publication_gate_verdict`. Две дословные копии были
    # находками 1–2 переписи ADR-870, и чинить их по отдельности значило бы однажды их
    # развести: ровно так 26.08 вторая дверь пропустила то, что первая отклоняла.
    if not args.dry_run and os.environ.get("SPA_SITE_PUSH_VERIFIED") != "1":
        _pub = publication_gate_verdict(all_files, runner_file=__file__)
        if _pub["kind"] == PUB_GATE_REFUSED:
            print(f"BLOCKED (publication gate REFUSED, rc={_pub['rc']}): {_pub['detail']}. "
                  f"The site-numbers shelf goes public only through "
                  f"scripts/safe_site_push.py with an owner approval. Not pushing.",
                  file=sys.stderr)
            sys.exit(PUBLICATION_GATE_EXIT)
        if _pub["kind"] == PUB_GATE_UNMEASURED:
            print(f"BLOCKED (publication gate NOT MEASURED, rc={_pub['rc']}): "
                  f"{_pub['detail']}. Про одобрение витрины НЕ сказано ничего — звать "
                  f"владельца подписывать неизмеренное нельзя, сперва разобрать, почему "
                  f"ворота не ответили. Not pushing.", file=sys.stderr)
            sys.exit(PUBLICATION_GATE_UNMEASURED_EXIT)

    # Своей КОПИИ этой ветки здесь больше нет (карточка
    # `inbox-interlok-owner-gate-zhivet-dvumya-doslov`, тот же порядок, что ADR-871 у
    # ворот публикации выше): читатель внешнего owner-gate ОДИН на оба CLI —
    # `owner_gate_verdict`. Контекст (автономность, метка `safe_site_push.py`) и путь к
    # сторожу живут ВНУТРИ читателя; CLI решает только КОД ВОЗВРАТА.
    if not args.dry_run:
        _og = owner_gate_verdict(all_files, message, runner_file=__file__)
        if _og["kind"] == OWNER_GATE_REFUSED:
            print(f"BLOCKED (owner-gate REFUSED, rc={_og['rc']}): {_og['detail']}. "
                  f"Autonomous site push must go through scripts/safe_site_push.py → "
                  f"owner card. Not pushing.", file=sys.stderr)
            sys.exit(3)
        if _og["kind"] == OWNER_GATE_UNMEASURED:
            print(f"BLOCKED (owner-gate NOT MEASURED, rc={_og['rc']}): {_og['detail']}. "
                  f"Not pushing.", file=sys.stderr)
            sys.exit(OWNER_GATE_UNMEASURED_EXIT)

    if args.pat and args.pat.strip():
        pat = args.pat.strip()
    else:
        try:
            pat = get_pat()
        except RuntimeError as e:
            print(str(e))
            sys.exit(2)

    if args.dry_run:
        print(f"DRY RUN — репо: {args.repo}, ветка: {args.branch}, файлов: {len(all_files)}")
    else:
        print(f"Batch-пуш {len(all_files)} файл(ов) → {args.repo} ({args.branch}) ОДНИМ коммитом...")

    try:
        result = batch_push(pat, all_files, message, args.repo, args.branch,
                            dry_run=args.dry_run, allow_overwrite=allow_overwrite)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        print(f"\nFAIL HTTP {e.code}: {body[:500]}")
        sys.exit(1)
    except AmbiguousDeliveryTree as e:
        print(f"\nОТКАЗ (дерево доставки не названо): {e}", file=sys.stderr)
        sys.exit(DELIVERY_TREE_EXIT)
    except DivergenceRefused as e:
        print(f"\nОТКАЗ (страж перезаписи): {e}", file=sys.stderr)
        sys.exit(4)
    except DeliveryUnverified as e:
        # Не «не доставили», а «доставили НЕ ТО» — тот же код выхода, что и в
        # каноническом CLI, чтобы вызывающие (safe_site_push, кастодиан) могли
        # различать эти случаи одинаково в обоих путях.
        print(f"\nОТКАЗ (сверка доставленного): {e}", file=sys.stderr)
        sys.exit(6)
    except DeliveryBytesDrifted as e:
        # Тот же код выхода, что в каноническом CLI: вызывающие
        # (`safe_site_push.py`, кастодиан) различают случаи одинаково в обоих
        # путях — иначе одна дверь отказывала бы понятно, а вторая общим FAIL.
        axis = ("РЕЖИМА файла" if isinstance(e, DeliveryModeDrifted)
                else "отправляемых байтов")
        print(f"\nОТКАЗ (слепок {axis}): {e}", file=sys.stderr)
        sys.exit(BYTES_DRIFT_EXIT)
    except Exception as e:
        print(f"\nFAIL: {e}")
        sys.exit(1)

    if result.get("dry_run"):
        print(f"\nDRY OK: {result['count']} файл(ов) попали бы в 1 коммит")
    elif result["count"] == 0:
        # Всё содержимое уже на remote ⇒ коммита нет вовсе (раньше здесь
        # создавался ПУСТОЙ коммит — и, для landing/**, лишняя сборка CF Pages).
        print(f"\nOK: {result['skipped']} файл(ов) уже на remote — коммита не потребовалось")
    else:
        print(f"\nOK: 1 коммит {result['commit'][:8]} со {result['count']} файл(ами)"
              f" (skipped={result['skipped']})")
    print(f"  {delivery_pin_summary()}")
    print(f"  {delivery_mode_summary()}")
    print(f"  {delivery_syntax_summary()}")
    sys.exit(0)


if __name__ == "__main__":
    main()
