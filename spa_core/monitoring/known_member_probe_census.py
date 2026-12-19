#!/usr/bin/env python3
"""spa_core/monitoring/known_member_probe_census.py — ПЕРЕПИСЬ ПРИБОРОВ БЕЗ ПРОБЫ «ИЗВЕСТНЫЙ ЧЛЕН».

# LLM_FORBIDDEN

Вопрос, на который отвечает прибор
----------------------------------
«У скольких приборов дерева, печатающих вердикт о НАСЕЛЕНИИ класса, в батарее
НЕТ пробы, которая спрашивает прибор о ЖИВОМ дереве и предъявляет ему
ИЗВЕСТНОГО ЧЛЕНА?»

Откуда взят вопрос
------------------
Заказ **G1029 п. 2** приказа владельца «Portfolio CIO» (хвост ADR-1040),
дословно:

    «Правило для следующего замера любого класса: прежде чем печатать
     население, предъявить ИЗВЕСТНОГО члена. Замер, не нашедший известного
     члена, мерой класса не является. Сколько ещё приборов дерева не имеют
     такой пробы — НЕ ИЗМЕРЕНО и нулём не считается.»

Класс найден не рассуждением, а трижды случившейся аварией ОДНОГО цикла
(#1179, ADR-1040): способ, названный заказом, НЕ НАХОДИЛ известного члена по
трём разным причинам (одно место объявления из двух · форма засева · его
глубина), и КАЖДЫЙ раз ответ выглядел как число. До того тем же кончились
#1046/#1047 (ADR-932: `✅ ПУСТ` при 19 зелёных тестах и 11/11 убитых мутациях)
и #1048 (прибор ДВАЖДЫ сказал «✅ ПУСТ» на непустом классе).

Почему проба обязана спрашивать ЖИВОЕ дерево
--------------------------------------------
Сцена в одноразовом каталоге проверяет ТУ ФОРМУ, которую автор держал в
голове, — и потому не способна опровергнуть саму форму. Ровно это и ломалось:
во всех трёх авариях синтетические сцены были ЗЕЛЕНЫ, а живой известный член
не находился. Поэтому предметом пробы объявлено сочетание, а не любая из
половин:

    ЖИВОЕ дерево  ∧  ИЗВЕСТНЫЙ член, названный НЕ из ответа прибора.

Это дословно форма пробы, которую заказ хвалит
(`test_the_surface_finds_every_known_member_of_the_class`, ADR-1040) и форма
проб у `_tracker_content_door` (#1015) и у `timeout_door_census` (ADR-620).

Три исхода, перечень ЗАКРЫТ, сумма равна населению (инв. #17)
-------------------------------------------------------------
``has_probe``   проба найдена — прибор НЕ член класса.
``no_probe``    проба не найдена — ПРЕДМЕТ КЛАССА. Род назван:
                ``battery_absent`` (батареи нет вовсе — худший род, и он
                отделён, потому что «нет пробы» и «нет батареи» чинятся
                разным) · ``battery_without_probe``.
``unmeasured``  прибор или батарея не прочитаны / не разобраны. Это НЕ «пробы
                нет»: о таком приборе не известно ничего.

Ошибка ответа идёт в сторону БОЛЬШЕГО населения, и это выбрано нарочно
---------------------------------------------------------------------
Форма пробы ЗАКРЫТА перечнями (ниже), поэтому настоящая проба в неузнанной
форме попадёт в ``no_probe``:

    население класса  ≤  `counts[no_probe]`

Мера, ошибающаяся в другую сторону, умеет объявить работу законченной — а это
дороже лишнего кандидата (тот же выбор и та же причина, что у
`_population_verdict_surface`).

ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ — ИЗВЕСТНЫЕ ЧЛЕНЫ ПО ОБЕ СТОРОНЫ
--------------------------------------------------------
Прибор, печатающий население класса без предъявления известного члена, был бы
ровно тем дефектом, который он мерит. Поэтому перед печатью населения
``calibrate()`` предъявляет ОБЕ стороны (`KNOWN_WITH_PROBE`,
`KNOWN_WITHOUT_PROBE`, каждая вычитана руками и несёт адрес пробы либо
причину её отсутствия), и форма, потерявшая известного члена, ОПРОВЕРГНУТА:
перепись тогда ОТКАЗЫВАЕТ (код 2, поимённо), а не печатает число.

Первая редакция формы этого прибора так и была опровергнута — и дважды:
``scripts/forbidden_reach_census.py`` терялся, потому что сцену строит
ПОМОЩНИК (засев не ходил в помощника), а ``timeout_door_census`` — потому что
его проба предъявляет члена через ``assertTrue(any(... endswith ...))``, а не
через ``assertIn``. Обе находки сохранены здесь как причины, по которым форма
именно такая.

Чего прибор НЕ доказывает
-------------------------
* ``has_probe`` не означает «проба верна»: он означает «проба предъявляет
  живому дереву названного члена». Верность самой пробы — следующий вопрос,
  и здесь он не измерен вовсе.
* Поверхность наследована у `_population_verdict_surface` целиком, вместе с
  её формой. Прибор, печатающий население в форме, которой та поверхность не
  знает, в население НЕ входит — замер: `observation_channel_env_census`
  (ADR-1040) объявляет исходы ТУПЛАМИ (`DECLARED_STATUSES`), а не парой
  строковых констант, и поверхностью НЕ НАЙДЕН. Поэтому он стоит в
  калибровке: детектор о нём отвечает, поверхность — нет.
* Засев идёт по ОДНОМУ файлу батареи и его помощникам. Помощник в СОСЕДНЕМ
  модуле не прослеживается — ось есть ПОВЕРХНОСТЬ (та же граница, о которую
  спотыкается сторож претензии `injected-clock`, ADR-897).

ADVISORY: прибор только ЧИТАЕТ дерево. Ни одного байта не правит, ни одного
подпроцесса не поднимает сам (поверхность берётся входом либо отдельным
зовом), о свежести не судит — значит ни одной двери к календарю и к номерам
процессов у него нет по построению.
"""
from __future__ import annotations

import ast
import copy
import json
import os
import pathlib
import re
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Iterable, Optional

# ───────────────────────────── объявленные исходы ────────────────────────────

HAS_PROBE = "has_probe"
NO_PROBE = "no_probe"
UNMEASURED = "unmeasured"
OUTCOMES: tuple[str, ...] = (HAS_PROBE, NO_PROBE, UNMEASURED)

BATTERY_ABSENT = "battery_absent"
BATTERY_WITHOUT_PROBE = "battery_without_probe"
NO_PROBE_RODS: tuple[str, ...] = (BATTERY_ABSENT, BATTERY_WITHOUT_PROBE)

SUBJECT_UNPARSED = "subject_unparsed"
BATTERY_UNPARSED = "battery_unparsed"
UNMEASURED_RODS: tuple[str, ...] = (SUBJECT_UNPARSED, BATTERY_UNPARSED)

#: Дверь, которой батарея достаёт прибор. Две, и они НЕ равносильны.
DOOR_IMPORT = "import"   #: привязка импорта — сильная дверь
DOOR_PATH = "path"       #: путь прибора строкой (CLI-прибор) — слабее
DOORS: tuple[str, ...] = (DOOR_IMPORT, DOOR_PATH)

#: РОЛЬ вхождения литерала-пути. Дверь `DOOR_PATH` до ADR-1295 выдавалась по
#: ЛЮБОМУ совпадению строки, и путь, лежащий ДАННЫМ (элемент `subjects=[…]`,
#: ключ подстрочного обращения, аргумент утверждения), читался так же, как
#: путь, который и ЕСТЬ инструмент (argv подпроцесса, аргумент загрузчика).
#: Цена измерена на живом носителе (ADR-1294): `tier_data_name_leak.py` получил
#: `has_probe` от ЧУЖОГО упоминания своего пути и вытолкнул сам себя из класса,
#: который был заведён контролировать.
#:
#: Ролей ТРИ, и третья не склеена с ответом (инв. #17): позиция, которую
#: разобрать не вышло, привязку НЕ СНИМАЕТ — она держит ВЕРХ вилки. Снимать
#: привязку по неразобранной позиции значило бы выдать «не измерено» за
#: «упоминание», то есть занизить население в ОБРАТНУЮ сторону.
ROLE_TOOL = "tool"          #: путь ЕСТЬ инструмент: его запускают либо грузят
ROLE_MENTION = "mention"    #: путь лежит ДАННЫМ: элемент коллекции, ключ, иск
ROLE_UNREAD = "role_unread" #: позиция НЕ РАЗОБРАНА — третий исход
PATH_ROLES: tuple[str, ...] = (ROLE_TOOL, ROLE_MENTION, ROLE_UNREAD)
#: Причина роли `ROLE_MENTION` у зова, который прибор НЕ НАЗЫВАЕТ вовсе — ни
#: ввезённым именем в голове, ни литералом пути в аргументе. Отдельная строка, а
#: не общее «упоминание»: «пути тут нет» и «путь тут лежит данным» — РАЗНЫЕ
#: наблюдения, и склеить их значило бы потерять ось замера (инв. #17).
CALL_NAMES_NOTHING = "зов не называет прибор ни именем, ни путём"
#: Причины третьего исхода, у которых ГОРИЗОНТ разбора ИСЧЕРПАН: цепь родителей
#: дошла до корня той структуры, которую читателю ДАЛИ, и над ним нет ничего —
#: не потому, что в коде ничего нет, а потому, что дальше читатель не видит.
#:
#: Разница существенна и ИЗМЕРЕНА (замер #1478): при горизонте, равном САМОМУ
#: ЗОВУ, эта причина объясняет **65 из 84** неразобранных позиций, а стоит
#: назвать горизонтом ДЕРЕВО батареи — **27** из них разрешаются (25 инструмент,
#: 2 упоминание). «Над вхождением ничего нет» было ответом о ГОРИЗОНТЕ, а
#: читалось как ответ о КОДЕ.
HORIZON_EXHAUSTED = "над вхождением нет ни зова, ни привязки"
#: Та же исчерпанность, но путь лежит в КОНТЕЙНЕРЕ. До #1478 здесь стоял
#: `ROLE_MENTION` («лежит в контейнере, зова над ним нет») — и это был
#: fail-OPEN ровно в ту сторону, против которой написан инв. #17:
#: `subprocess.run([sys.executable, <путь>])` контейнер ТОЖЕ пересекает, и
#: бегун над ним стои́т ВЫШЕ горизонта. Население этой ветки на вершине
#: ИЗМЕРЕНО и равно НУЛЮ (29 из 29 упоминаний замера #1478 приходят из
#: утверждения либо из чужого зова, ни одно — отсюда), поэтому смена исхода
#: ничего сегодня не двигает; она закрывает РОСТ.
HORIZON_EXHAUSTED_IN_CONTAINER = (
    "путь лежит в контейнере, а ГОРИЗОНТ исчерпан — что над контейнером, НЕ ИЗМЕРЕНО")
#: Приписка к третьему исходу, когда объемлющую структуру читателю НЕ НАЗВАЛИ.
#: Без неё «не измерено» неотличимо от «измерено и пусто» (инв. #17).
HORIZON_UNNAMED = "ГОРИЗОНТ: объемлющая структура НЕ НАЗВАНА входом"
#: Горизонт НАЗВАН, но этого зова в нём нет: карта родителей построена от
#: ДРУГОЙ структуры (преобразованная копия тела, чужое дерево). Отдельная
#: причина, а не молчаливый откат к горизонту-зову: откат дал бы ответ о
#: горизонте, которого вызывающий не называл, и никому бы об этом не сказал.
HORIZON_MISSES_THE_CALL = "названный ГОРИЗОНТ этого зова не содержит"

#: Зовы, ЗАПУСКАЮЩИЕ либо ГРУЗЯЩИЕ файл по пути. Перечень ЗАКРЫТ и назван:
#: редакция, пропускающая `subprocess.run([sys.executable, rel, …])`, сломала бы
#: честный путь — предупреждение карточки, проверенное замером.
RUNNER_CALLS: frozenset[str] = frozenset({
    "run", "Popen", "check_output", "check_call", "call",
    "run_path", "run_module",
    "spec_from_file_location", "SourceFileLoader", "exec_module",
})
#: Головы, при которых короткое имя бегуна (`run`, `call`) есть именно бегун.
#: Без головы `run` — слишком частое имя, чтобы читать его бегуном вслепую.
RUNNER_HEADS: frozenset[str] = frozenset({
    "subprocess", "runpy", "importlib", "util", "ilu", "sp", "sub",
})
#: Зовы, СТРОЯЩИЕ путь. Роли сами по себе не несут: значение течёт дальше, и
#: вердикт выносит то, куда оно пришло. Значение здесь остаётся ПУТЁМ — именно
#: поэтому бегун над строителем делает путь инструментом.
BUILDER_CALLS: frozenset[str] = frozenset({
    "join", "Path", "PurePath", "PurePosixPath", "str", "fspath", "abspath",
    "realpath", "resolve", "relative_to", "normpath", "expanduser", "format",
    "open", "parse", "mkdir",
    "exists", "is_file", "is_dir", "with_suffix", "as_posix", "encode", "decode",
})
#: ФАЙЛОВЫЕ ДВЕРИ: зов КОНСУМИРУЕТ путь как ФАЙЛ, и значение зова путём НЕ
#: ЯВЛЯЕТСЯ (ADR-1302). До него все они лежали среди СТРОИТЕЛЕЙ, то есть дверь
#: говорила «значение течёт дальше, вердикт вынесет то, куда оно пришло», — а
#: течь было нечему: `shutil.copy2` возвращает ПУТЬ ПРИЁМНИКА, `os.remove` и
#: `write_text` не возвращают пути вовсе. Поэтому цепь уходила в тело функции и
#: падала в «вхождение внутри FunctionDef» — третий исход по ПОЗИЦИИ там, где у
#: вхождения есть НАПРАВЛЕНИЕ.
#:
#: **Направление и есть предмет:** путь прибора ИСТОЧНИКОМ настоящих байтов
#: (`shutil.copy2(<прибор>, сцена)` — батарея вносит в сцену НАСТОЯЩИЙ прибор)
#: против пути как МЕСТА, куда сцена пишет СВОЮ ЗАГЛУШКУ
#: (`open(<путь в сцене>, "w").write(STUB)` — байтов прибора тут нет ни одного).
#: Склеить их значило бы отвечать одним словом о двух противоположных
#: наблюдениях: в первом привязка батареи к прибору НАСТОЯЩАЯ, во втором её нет.
FILE_DOOR_COPY: frozenset[str] = frozenset({
    "copy", "copy2", "copyfile", "copytree",
})
#: Двери ЗАПИСИ: направление несёт ПРИЁМНИК зова, а не аргумент.
FILE_DOOR_SINK: frozenset[str] = frozenset({"write_text", "write_bytes"})
#: Двери УДАЛЕНИЯ: направления у вхождения НЕТ ни одного — путь здесь не
#: источник байтов и не место записи. Третий исход с НАЗВАННОЙ причиной, а не
#: подстановка любой из двух сторон.
FILE_DOOR_ERASE: frozenset[str] = frozenset({"remove", "unlink"})
#: Дверь, у которой направление решает РЕЖИМ, — единственный тайл, намеренно
#: лежащий И среди строителей: `open(<путь>)` отдаёт ДЕСКРИПТОР, и цепь через
#: `with … as fh` → `fh.read()` → утверждение разбирается ПРАВИЛЬНО с ADR-1298.
#: Направление спрашивается только у режима ЗАПИСИ; чтение остаётся строителем.
FILE_DOOR_MODE: frozenset[str] = frozenset({"open"})
FILE_DOOR_CALLS: frozenset[str] = (
    FILE_DOOR_COPY | FILE_DOOR_SINK | FILE_DOOR_ERASE | FILE_DOOR_MODE)
#: Направления. Их ДВА, и третьего не дано — но «направление НЕ НАЗВАНО» есть
#: самостоятельный исход, и он не сливается ни с одним из двух (инв. #17).
DIR_SOURCE = "file_source"   #: путь — ИСТОЧНИК настоящих байтов прибора
DIR_SINK = "file_sink"       #: путь — МЕСТО, куда пишет сцена
DIR_UNNAMED = "file_unnamed"  #: направление НЕ ИЗМЕРЕНО, причина НАЗВАНА
FILE_SOURCE_WHY = "ИСТОЧНИК настоящих байтов прибора у файловой двери"
FILE_SINK_WHY = (
    "МЕСТО, куда сцена пишет СВОИ байты — байтов прибора тут нет ни одного")
FILE_DOOR_ERASED = (
    "файловая дверь УДАЛЕНИЯ: направления у вхождения нет — ни источник "
    "байтов, ни место записи")
FILE_DOOR_MODE_UNREAD = (
    "режим файловой двери НЕ ЛИТЕРАЛ — направление НЕ ИЗМЕРЕНО")
FILE_DOOR_SLOT_UNREAD = (
    "слот файловой двери НЕ НАЗВАН — направление НЕ ИЗМЕРЕНО")
#: Вхождение лежит в ПРИЁМНИКЕ копии. О зове это не говорит ничего: источником
#: могло прийти ИМЯ настоящего прибора, и «места записи» тут мало — у копии
#: ИСТОЧНИК ЕСТЬ, и спрашивать надо его. Третий исход, а не `DIR_SINK`.
FILE_DOOR_COPY_SINK = (
    "вхождение в ПРИЁМНИК копии — об ИСТОЧНИКЕ оно не говорит, байты прибора "
    "могли прийти ИМЕНЕМ")
#: ИМЯ пришло к МЕСТУ записи. У имени вхождений МНОГО, и оси «все ли они
#: учтены» у читателя имён НЕТ — поэтому третий исход, а не `DIR_SINK`.
FILE_DOOR_SINK_AT_NAME = (
    "ИМЯ приходит к МЕСТУ записи, а прочие его вхождения НЕ УЧТЕНЫ — о пути "
    "это не отвечает")
#: СОДЕРЖИМОЕ пути пришло к файловой двери: направление сказало бы о БАЙТАХ, а
#: не о пути. Дословный близнец `CONTENT_AT_RUNNER` (ADR-1298) — и причина та
#: же: подставить сюда ответ о пути значило бы растить привязку, которой нет.
CONTENT_AT_FILE_DOOR = (
    "СОДЕРЖИМОЕ пути пришло к файловой двери — о ПУТИ направление не говорит")
#: Причины ТРЕТЬЕГО исхода файловой двери, ЗАМКНУТЫЙ перечень. Он читается
#: ДВУМЯ читателями (`path_literal_role` и `_role_of_name`), и своя копия у
#: второго означала бы причину, которую первый пробрасывает, а второй теряет.
FILE_DOOR_UNREAD_WHYS: tuple[str, ...] = (
    FILE_DOOR_ERASED, FILE_DOOR_MODE_UNREAD, FILE_DOOR_SLOT_UNREAD,
    FILE_DOOR_COPY_SINK, FILE_DOOR_SINK_AT_NAME, CONTENT_AT_FILE_DOOR)
#: Зовы, чьё значение есть СОДЕРЖИМОЕ файла по пути, а не сам путь (ADR-1298).
#: Род назван ОТДЕЛЬНО от `BUILDER_CALLS`, и различие не косметическое: над
#: строителем бегун означает «путь ЕСТЬ инструмент», а над читателем — «байты
#: пришли к бегуну», и это ДРУГОЕ утверждение. До ADR-1298 `read_text` лежал
#: среди строителей, поэтому `subprocess.run(p.read_text())` объявлялся
#: запуском ПУТИ — fail-OPEN ровно в сторону «инструмент», то есть в сторону
#: несуществующей привязки.
CONTENT_CALLS: frozenset[str] = frozenset({
    "read", "readlines", "read_text", "read_bytes", "splitlines",
})
#: Зовы, ПЕРЕЧИСЛЯЮЩИЕ значение: элемент наследует РОВНО то, что нёс контейнер
#: (ADR-1299). Род назван ОТДЕЛЬНО от `CONTENT_CALLS` намеренно: `ast.walk(tree)`
#: перечисляет узлы СОДЕРЖИМОГО, а `Path(x).walk()` — ПУТИ, и признак байтов
#: здесь не ставится, а НАСЛЕДУЕТСЯ. Поставь его — и бегун над `Path.walk()`
#: отвечал бы «байты у бегуна» там, где путь ЕСТЬ инструмент (fail-OPEN в
#: сторону «не измерено»); сними наследование — и `ast.walk` объявил бы
#: инструментом текст, который батарея лишь читает.
TRAVERSAL_CALLS: frozenset[str] = frozenset({
    "walk", "iter_child_nodes", "iter_fields",
})
_ROLE_CONTAINERS = (ast.List, ast.Tuple, ast.Set, ast.Dict)
#: Предел подъёма по цепи родителей. Длиннее — НЕ РАЗОБРАНО, а не «данное».
_ROLE_MAX_HOPS = 24
#: Предел ЦЕПИ ИМЁН: `path = join(…)` → `with open(path) as fh` → `src =
#: fh.read()` → `assertIn(…, src)` есть ТРИ звена, и до ADR-1298 трал обрывался
#: на ВТОРОМ. Предел назван, а его исчерпание есть ТРЕТИЙ исход с причиной
#: (`NAME_CHAIN_EXHAUSTED`), а не «данное» (инв. #17).
_ROLE_MAX_NAME_HOPS = 4
#: Цепь имён оборвана ПРЕДЕЛОМ — это не «значение никуда не пришло».
NAME_CHAIN_EXHAUSTED = (
    "цепь имён оборвана ПРЕДЕЛОМ — куда пришло значение, НЕ ИЗМЕРЕНО")
#: Цепь имён разобрана до конца и никуда не пришла. Текст СОХРАНЁН дословно:
#: по нему считают род отчёты приборов класса.
NAME_CHAIN_NOWHERE = "имя привязано, путь его использования не разобран"
#: СОДЕРЖИМОЕ пришло к бегуну. Это НЕ запуск пути и НЕ упоминание: байты может
#: исполнить `compile`/`exec`, и этого вопроса дверь не решает (третий исход).
CONTENT_AT_RUNNER = (
    "СОДЕРЖИМОЕ пути пришло к бегуну — запуском ПУТИ это не является")
#: СОДЕРЖИМОЕ пути идёт в утверждение: батарея утверждает о ТЕКСТЕ прибора, а
#: не зовёт его. Отдельная причина от «аргумент утверждения»: там в утверждение
#: идёт САМ ПУТЬ, здесь — его байты.
CONTENT_IN_CLAIM = "СОДЕРЖИМОЕ пути идёт в утверждение"

#: Хопов ПОТОКА ПАРАМЕТРА — РОВНО ОДИН (ADR-1300). Путь, уехавший аргументом в
#: помощника, ОПРЕДЕЛЁННОГО в дереве батареи, судится по тому, куда приходит
#: ПАРАМЕТР этого помощника. Второй хоп НЕ открыт намеренно: его население
#: НЕ ИЗМЕРЕНО, а предел, исчерпание которого есть названный третий исход,
#: честнее открытой глубины, у которой нет замера (инв. #17).
_ROLE_MAX_PARAM_HOPS = 1
#: Адресата зова в дереве разбора НЕТ — ни функции модуля, ни метода объемлющего
#: класса. Это «не измерено», а НЕ «значение никуда не пришло»: помощник может
#: жить в другом модуле, и его параметр оттуда не виден ПО ПОСТРОЕНИЮ.
PARAM_HOP_NO_DEF = (
    "адресат зова в дереве батареи НЕ ОПРЕДЕЛЁН — поток параметра НЕ ИЗМЕРЕН")
#: Аргумент не ложится в НАЗВАННЫЙ параметр: `*args`/`**kwargs`, звёздочка перед
#: позицией, индекс за пределами перечня. Угадать слот значило бы отвечать о
#: параметре, которого зов не называл.
PARAM_HOP_NO_SLOT = (
    "аргумент не ложится в НАЗВАННЫЙ параметр — поток параметра НЕ ИЗМЕРЕН")
#: Хопы потока параметра исчерпаны ПРЕДЕЛОМ. Отдельная причина от «параметр
#: никуда не пришёл»: склей их — и починка «а куда же всё-таки пришло» искалась
#: бы не там (дословно урок `NAME_CHAIN_EXHAUSTED`).
PARAM_HOP_EXHAUSTED = (
    "хопы потока ПАРАМЕТРА исчерпаны ПРЕДЕЛОМ — куда пришло значение, НЕ ИЗМЕРЕНО")
#: Параметр помощника разобран до конца и никуда не пришёл.
PARAM_HOP_NOWHERE = (
    "параметр помощника привязан, путь его использования не разобран")

#: Форма ИМЕНИ известного члена. Перечень ЗАКРЫТ, и каждая форма названа:
#: лишняя форма пустила бы ярлык состояния (`"measured"`, `"ci"`) за имя
#: члена, а это ровно та подмена, против которой прибор написан.
ITEM_PATH = "path"               #: 'spa_core/monitoring/watcher.py', '_probe.py'
ITEM_UPPER = "upper"             #: 'SPA_PYTEST_STREAM'
ITEM_DECLARED = "declared_loop"  #: переменная цикла по ОБЪЯВЛЕННОМУ перечню
#: Ось известных членов названа САМИМ прибором, и батарея утверждает о ней на
#: живом дереве (`assertEqual([], census.declared_outside_form)`). Сильнейшая
#: форма — перечень берётся у источника, а не копией, — и ровно поэтому в ней
#: НЕТ литерала-имени: без этой формы терялся известный член
#: `_population_verdict_surface` (замер этого цикла).
ITEM_DECLARED_SLOT = "declared_slot"
#: ТОЧЕЧНОЕ имя модуля — тот же член, что и `ITEM_PATH`, названный другой
#: нотацией: `'spa_core.monitoring.findings_bridge'` против
#: `'spa_core/monitoring/findings_bridge.py'`. Форма признаётся ТОЛЬКО по
#: ПРОВЕНАНСУ: литерал обязан называть файл В СУДИМОМ ДЕРЕВЕ (`names_a_module`).
#:
#: Провенанс здесь не украшение, и его цена ИЗМЕРЕНА (замер #1471 на 31 литерале
#: рода `item_form_unread`): по ОДНОЙ ЛИШЬ ФОРМЕ («точки и идентификаторы»)
#: через дверь прошла бы `'self.data_dir'` — проза, называющая атрибут, а не
#: член. Файла `self/data_dir.py` в дереве нет, и провенанс её отсекает, не
#: отсекая `spa_core.monitoring.findings_bridge`, у которого файл ЕСТЬ.
ITEM_DOTTED_MODULE = "dotted_module"
ITEM_FORMS: tuple[str, ...] = (ITEM_PATH, ITEM_UPPER, ITEM_DECLARED,
                               ITEM_DECLARED_SLOT, ITEM_DOTTED_MODULE)

_PATH_ITEM = re.compile(
    r"^[\w./\-]+\.(py|json|jsonl|md|yml|yaml|sh|astro|js|ts|txt|plist)$")
_UPPER_ITEM = re.compile(r"^[A-Z][A-Z0-9_]{2,}$")
_DECLARED_SOURCE = re.compile(r"(KNOWN|DECLARED|EXPECTED|SCENES|MEMBERS)")
#: Точечное имя: два и более сегмента-идентификатора. Это ТОЛЬКО форма записи —
#: вердикт о ней выносит провенанс (`names_a_module`), а не этот шаблон.
_DOTTED_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+$")
#: Имя ключа/атрибута, которым ПРИБОР называет ось известных членов.
_DECLARED_SLOT = re.compile(r"(known|declared|expected|member)", re.IGNORECASE)

#: Каталоги батарей. Объявлены, а не найдены обходом: набор, который гейтит CI,
#: назван в `CLAUDE.md` одной строкой, и расхождение с ним краснит сторожа.
BATTERY_DIRS: tuple[str, ...] = (
    "spa_core/tests", "scripts/tests", "tests", "studio_shell", "research/cards",
)

#: Имена, по которым видно, что корень НЕ живой. Сцена в одноразовом каталоге
#: проверяет форму автора и потому формой пробы не является (см. докстроку).
_DISPOSABLE = re.compile(
    r"(TemporaryDirectory|mkdtemp|mkstemp|tempfile|NamedTemporaryFile)")

_ASSERT_METHODS = frozenset({
    "assertIn", "assertEqual", "assertTrue", "assertGreater", "assertGreaterEqual",
    "assertCountEqual", "assertSetEqual", "assertLess", "assertNotIn",
})

#: Методы-ПОДГОТОВКИ, чей вызов харнесс гарантирует ДО каждого теста того же
#: класса (`unittest` — `setUp`/`setUpClass`/`asyncSetUp`, `pytest` —
#: `setup_method`/`setup_class`). Перечень ЗАКРЫТ: имя вне него харнессом не
#: гарантировано, и считать его подготовкой значило бы объявить пробой зов,
#: который может не состояться вовсе.
#:
#: ОДНО ИМЯ — ОДИН ОБЪЕКТ (урок цикла #274). Этот же перечень читает
#: `spa_core/monitoring/probe_candidate_root_census.py`, и расхождение двух
#: копий означало бы, что два прибора одного семейства считают подготовкой
#: РАЗНОЕ — то есть отвечают на разные вопросы под одним словом.
FIXTURE_METHODS: frozenset[str] = frozenset({
    "setUp", "setUpClass", "asyncSetUp", "setup_method", "setup_class",
})


class Refused(Exception):
    """Предпосылка переписи не обеспечена — отказ с названной причиной."""


# ───────────────────────────── элементарные формы ────────────────────────────


def names_a_module(root: "pathlib.Path | str", dotted: str) -> bool:
    """Называет ли ТОЧЕЧНЫЙ литерал модуль СУДИМОГО дерева.

    Дверь ОДНА на всех читателей формы `ITEM_DOTTED_MODULE`: разойдись копии —
    один читатель считал бы членом то, чего другой членом не считает.

    Вопрос задаётся ДЕРЕВУ (`is_file`), а не форме записи, и ровно этим форма
    отличается от шаблона `_DOTTED_NAME`: шаблон отвечает «похоже на точечное
    имя», дверь — «такой модуль в судимом дереве ЕСТЬ». Шаблон без двери
    пустил бы за имя члена `'self.data_dir'` (замер #1471).

    Дерево — ВХОД: умолчания у него нет НАМЕРЕННО. Дверь, спросившая СВОЁ
    дерево вместо судимого, ответила бы на свой вопрос (ADR-796).

    ПАКЕТ членом НЕ признаётся, и это выбор НАПРАВЛЕНИЯ ошибки, а не недосмотр:
    `has_probe` снимает прибор с населения класса, поэтому КАЖДОЕ расширение
    формы двигает перепись в сторону МЕНЬШЕГО класса — ту самую, в которой
    ошибаться нельзя. `'spa_core.monitoring'` называет в дереве настоящий
    каталог, но членом поверхности является МОДУЛЬ, и зачесть пакет значило бы
    расширить дверь на население, которого замер #1471 не видел НИ ОДНОГО.
    """
    if not _DOTTED_NAME.match(dotted):
        return False
    parts = dotted.split(".")
    module = pathlib.Path(root).joinpath(*parts[:-1]) / (parts[-1] + ".py")
    return module.is_file()


def item_form(node: ast.AST, declared_vars: frozenset[str]) -> Optional[str]:
    """Форма ИМЕНИ известного члена у выражения `node`, либо None.

    Перечень форм ЗАКРЫТ (`ITEM_FORMS`). Прозаический литерал («НЕ ИЗМЕРЕНО»,
    «measured») именем члена не является и формы не имеет — иначе проба о
    СТАТУСЕ считалась бы пробой о ЧЛЕНЕ.
    """
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            if _PATH_ITEM.match(sub.value) or "/" in sub.value:
                return ITEM_PATH
            if _UPPER_ITEM.match(sub.value):
                return ITEM_UPPER
        if isinstance(sub, ast.Name) and sub.id in declared_vars:
            return ITEM_DECLARED
    return None


def _names(node: ast.AST) -> set[str]:
    """Имена, на которые ссылается выражение (включая `self.<имя>`)."""
    out: set[str] = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name):
            out.add(sub.id)
        elif isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name) \
                and sub.value.id == "self":
            out.add("self." + sub.attr)
    return out


def subject_keys(rel: str) -> frozenset[str]:
    """Имена, под которыми батарея способна ввезти прибор `rel`.

    Две формы, и вторая обязательна: `scripts/*.py` батареи ввозят ГОЛЫМ
    именем после `sys.path.insert(0, …/scripts)`, и дверь, знавшая только
    точечную форму, теряла `scripts/forbidden_reach_census.py` — известного
    члена с живой батареей (замер этого цикла).
    """
    keys = {rel[:-3].replace("/", ".")}
    parts = rel[:-3].split("/")
    if parts[0] == "scripts" and len(parts) == 2:
        keys.add(parts[1])
    return frozenset(keys)


def scope_nodes(node: ast.AST) -> list[ast.AST]:
    """Узлы ОДНОЙ области видимости: в тела вложенных функций и классов не ходим.

    Разделение обязательно и измерено: имя `root` в одном тесте происходит от
    `__file__`, а в соседнем — от `TemporaryDirectory()`. Пока оба множества
    считались по ВСЕМУ файлу, одноразовое имя отравляло живое, и форма теряла
    известного члена (`_population_verdict_surface`, замер этого цикла). Это
    та же ошибка, что «контейнер привязкой НЕ является» у сторожа
    `injected-clock`, только по области видимости, а не по форме выражения.
    """
    out: list[ast.AST] = []
    stack = list(ast.iter_child_nodes(node))
    while stack:
        cur = stack.pop()
        out.append(cur)
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        stack.extend(ast.iter_child_nodes(cur))
    return out


def live_root_names(tree: ast.AST, inherited: frozenset[str] = frozenset(),
                    disposable: frozenset[str] = frozenset()) -> frozenset[str]:
    """Имена, чьё значение происходит от ЖИВОГО корня дерева.

    Якорь — `__file__`: единственное выражение, которое называет дерево, в
    котором прогон идёт. Засев идёт ДО НЕПОДВИЖНОЙ ТОЧКИ (урок ADR-1040:
    привязка через одно имя терялась), а привязка, пришедшая из одноразового
    каталога, НЕ живая и отсекается явно.
    """
    live: set[str] = set(inherited)
    nodes = scope_nodes(tree)
    changed = True
    while changed:
        changed = False
        for node in nodes:
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and node.value is not None:
                targets, value = [node.target], node.value
            elif isinstance(node, ast.withitem) and node.optional_vars is not None:
                targets, value = [node.optional_vars], node.context_expr
            else:
                continue
            src = ast.unparse(value)
            if _DISPOSABLE.search(src) or (_names(value) & disposable):
                continue
            seeded = "__file__" in src or bool(_names(value) & live)
            if not seeded:
                continue
            for tgt in targets:
                for name in _names(tgt):
                    if name not in live:
                        live.add(name)
                        changed = True
    return frozenset(live)


def disposable_names(tree: ast.AST, inherited: frozenset[str] = frozenset(),
                     makers: frozenset[str] = frozenset()) -> frozenset[str]:
    """Имена, чьё значение происходит от ОДНОРАЗОВОГО каталога.

    Вопрос обязателен и отдельный: без него правило «умолчание прибора живое»
    объявляло живым зов `census.measure(root)` по tempfile-каталогу — то есть
    теряло известного члена со стороны «пробы НЕТ» (замер этого цикла,
    `scripts/forbidden_reach_census.py`). Засев до неподвижной точки той же
    формы, что у живого корня.
    """
    disposable: set[str] = set(inherited)
    nodes = scope_nodes(tree)
    changed = True
    while changed:
        changed = False
        for node in nodes:
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and node.value is not None:
                targets, value = [node.target], node.value
            elif isinstance(node, ast.withitem) and node.optional_vars is not None:
                targets, value = [node.optional_vars], node.context_expr
            else:
                continue
            src = ast.unparse(value)
            via_maker = any(isinstance(call, ast.Call) and _calls_name(call, makers)
                            for call in ast.walk(value))
            if not (_DISPOSABLE.search(src) or (_names(value) & disposable) or via_maker):
                continue
            for tgt in targets:
                for name in _names(tgt):
                    if name not in disposable:
                        disposable.add(name)
                        changed = True
    return frozenset(disposable)


def helpers_making_disposable(tree: ast.AST) -> frozenset[str]:
    """Помощники файла, из которых выходит ОДНОРАЗОВЫЙ каталог.

    Без этого вопроса одноразовость терялась на ОДНОМ хопе: `tmp = _tree({…})`
    не содержит ни слова `tempfile`, и зов прибора по такому `tmp` объявлялся
    живым — то есть форма объявляла пробу там, где её вычитали отсутствующей
    (`haystack_origin_census`, замер этого цикла). Засев до неподвижной точки:
    помощник помощника тоже дверь.
    """
    reach: set[str] = set()
    changed = True
    while changed:
        changed = False
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name.startswith("test_") or node.name in reach:
                continue
            src = ast.unparse(node)
            if _DISPOSABLE.search(src) or any(
                    isinstance(call, ast.Call) and _calls_name(call, reach)
                    for call in ast.walk(node)):
                reach.add(node.name)
                reach.add("self." + node.name)
                changed = True
    return frozenset(reach)


def declared_loop_vars(fn: ast.AST) -> frozenset[str]:
    """Переменные цикла, бегущего по ОБЪЯВЛЕННОМУ перечню известных членов."""
    out: set[str] = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.For) and _DECLARED_SOURCE.search(ast.unparse(node.iter)):
            out |= _names(node.target)
    return frozenset(out)


# ───────────────────────────── дверь к прибору ────────────────────────────────


#: Зовы ЗАГРУЗЧИКА — ВТОРАЯ дверь ввоза. Имена свободны от точечной формы
#: нарочно: батареи зовут их и как `importlib.util.spec_from_file_location`, и
#: как `spec_from_file_location` после `from importlib.util import …`.
LOADER_SPEC_CALL = "spec_from_file_location"
LOADER_MODULE_CALL = "module_from_spec"


def subject_path_strs(keys: frozenset[str]) -> frozenset[str]:
    """Строки, которыми батарея называет ПУТЬ к прибору `keys`.

    Дверь ОДНА с `subject_keys`: путь выводится из ключа, а не набирается
    рядом второй копией. Разойдись они — загрузчик искали бы по одному имени,
    а импорт по другому, то есть две двери ввоза отвечали бы о РАЗНЫХ приборах.
    """
    out: set[str] = set()
    for key in keys:
        rel = key.replace(".", "/") + ".py"
        out.add(rel)
        out.add(rel.rsplit("/", 1)[-1])
    return frozenset(out)


def _names_subject_path(value: ast.AST, paths: frozenset[str],
                        live: frozenset[str], path_names: frozenset[str]) -> bool:
    """Называет ли выражение ПУТЬ к прибору В ЖИВОМ дереве.

    Живость спрашивается ЗДЕСЬ, а не оставляется на потом, и это выбор в
    сторону БОЛЬШЕГО населения (та же причина, что у всей формы — см.
    докстроку модуля): путь, собранный в одноразовом каталоге
    (`tmp_path / "scripts" / "<прибор>.py"`), есть СЦЕНА, а сцена формой пробы
    не является по построению. Считать её привязкой значило бы объявить
    `has_probe` там, где живого дерева прибору не предъявляли ни разу.
    """
    if _names(value) & path_names:
        return True
    src = ast.unparse(value)
    if not any(p in src for p in paths):
        return False
    return "__file__" in src or bool(_names(value) & live)


def loader_bindings(tree: ast.AST, keys: frozenset[str]) -> set[str]:
    """Имена, под которыми батарея держит прибор, ввезённый ЗАГРУЗЧИКОМ.

    Приборы `scripts/*.py` пакетом не являются, и батарея обязана ввозить их
    по ПУТИ (`importlib.util.spec_from_file_location`). Пока дверь ввоза
    читала только оператор `import`, ни одно имя такой батареи не пятналось
    живым ответом, и детектору не было видно НИ ОДНОГО её утверждения —
    вердикт `no_probe` о таком приборе был признанием «я не смотрел» под видом
    «пробы нет» (инв. #17). Замер цикла #1469 (ADR-1291): так терялось 13
    приборов класса, 11 из них — среди красных имён храповика.

    Цепь из трёх звеньев, и засев идёт ДО НЕПОДВИЖНОЙ ТОЧКИ, потому что
    фабрика объявлена РАНЬШЕ своего зова:

        `_TOOL = REPO / "scripts" / "<прибор>.py"`      → путь
        `spec = spec_from_file_location("…", _TOOL)`    → спецификация
        `mod  = module_from_spec(spec)`                 → модуль
        `return mod` внутри `_load()` ⇒ `kmlc = _load()` → то же имя через фабрику
    """
    paths = subject_path_strs(keys)
    live = live_root_names(tree)
    path_names: set[str] = set()
    specs: set[str] = set()
    mods: set[str] = set()
    factories: set[str] = set()
    param_factories = loader_path_factories(tree, live)
    param_defaults: dict[str, dict[str, ast.AST]] = {}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and fn.name in param_factories:
            param_defaults[fn.name] = _param_slots(fn)[1]

    changed = True
    while changed:
        changed = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) \
                    and node.value is not None:
                targets, value = [node.target], node.value
            else:
                continue
            # Порядок ЗВЕНЬЕВ есть часть меры, и он обратен порядку цепи:
            # зов загрузчика СПРАШИВАЕТСЯ РАНЬШЕ общего признака «называет
            # путь». Спроси путь первым — и `spec = spec_from_file_location(…,
            # _TOOL)` попало бы в путь (оно ссылается на `_TOOL`), звено
            # «спецификация» не родилось бы ни разу, и цепь обрывалась бы молча
            # (замерено на `test_known_member_list_census.py`: mods пусты).
            bucket: Optional[set[str]] = None
            if isinstance(value, ast.Call):
                if _loader_call_names_subject(value, paths, live,
                                              frozenset(path_names)):
                    bucket = specs
                elif _is_loader_module_call(value, frozenset(specs)):
                    bucket = mods
                elif _calls_name(value, factories):
                    bucket = mods
                elif isinstance(value.func, ast.Name) \
                        and value.func.id in param_factories \
                        and _factory_call_names_subject(
                            value, param_factories[value.func.id],
                            param_defaults.get(value.func.id, {}),
                            paths, live, frozenset(path_names)):
                    bucket = mods
            if bucket is None and _names_subject_path(value, paths, live,
                                                      frozenset(path_names)):
                bucket = path_names
            if bucket is None:
                continue
            for tgt in targets:
                for name in _names(tgt):
                    # Голое `self` привязкой НЕ является: `_names` отдаёт и
                    # `self`, и `self.<имя>` у одного `self.m = …`, а
                    # `is_instrument_call` судит по ГОЛОВЕ точечного имени —
                    # запиши `self`, и зовом прибора стал бы КАЖДЫЙ
                    # `self.assertEqual(…)`, то есть проба нашлась бы у любой
                    # батареи (замерено на `test_named_data_dir_census.py`).
                    if name == "self":
                        continue
                    if name not in bucket:
                        bucket.add(name)
                        changed = True
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name in factories:
                continue
            # Фабрика отдаёт САМ МОДУЛЬ. `return kmlc.measure(...)` отдаёт
            # ОТВЕТ прибора, а не прибор, и считать его фабрикой значило бы
            # записать в привязки имена ответов (замерено: на
            # `test_known_member_list_census.py` так пришли `gaps`, `named`,
            # `why`, `v` — то есть мера поехала в сторону МЕНЬШЕГО населения,
            # а это именно та сторона, которой ошибаться нельзя).
            if _returns_the_module(node, mods, frozenset(specs)):
                factories.add(node.name)
                factories.add("self." + node.name)
                changed = True
    return mods


def _returns_the_module(fn: ast.AST, locals_mod: set[str],
                        specs: frozenset[str]) -> bool:
    """Отдаёт ли фабрика САМ МОДУЛЬ — голым именем либо зовом загрузчика.

    Форм возврата ДВЕ, и обе живые: `mod = module_from_spec(spec); return mod`
    и `return module_from_spec(spec)` без промежуточного имени. `return
    census.measure(...)` ни одной из них не является — это ОТВЕТ прибора, и
    считать его модулем значило бы записать в привязки имена ответов.
    """
    for sub in ast.walk(fn):
        if not isinstance(sub, ast.Return) or sub.value is None:
            continue
        if isinstance(sub.value, ast.Name) and sub.value.id in locals_mod:
            return True
        if isinstance(sub.value, ast.Call) and _is_loader_module_call(sub.value, specs):
            return True
    return False


def _location_argument(call: ast.Call) -> Optional[ast.AST]:
    """Аргумент-ПУТЬ у `spec_from_file_location(name, location)`.

    Подпись закреплена stdlib: второй позиционный слот либо ключ `location`.
    """
    for kw in call.keywords:
        if kw.arg == "location":
            return kw.value
    if len(call.args) >= 2:
        return call.args[1]
    return None


def _param_slots(fn: ast.AST) -> tuple[list[str], dict[str, ast.AST]]:
    """Параметры функции В ПОРЯДКЕ объявления и их умолчания."""
    spec = getattr(fn, "args", None)
    if spec is None:
        return [], {}
    positional = [a.arg for a in list(spec.posonlyargs) + list(spec.args)]
    names = positional + [a.arg for a in spec.kwonlyargs]
    defaults: dict[str, ast.AST] = {}
    tail = [d for d in spec.defaults if d is not None]
    for name, default in zip(positional[len(positional) - len(tail):], tail):
        defaults[name] = default
    for arg, default in zip(spec.kwonlyargs, spec.kw_defaults):
        if default is not None:
            defaults[arg.arg] = default
    return names, defaults


def loader_path_factories(tree: ast.AST,
                          live: frozenset[str] = frozenset()) -> dict[str, tuple]:
    """Фабрики, которым ПУТЬ прибора приходит АРГУМЕНТОМ, а не захватом.

    Три живые батареи остались невидимыми и после того, как дверь загрузчика
    научилась читать прямую цепь (замер этого цикла, 3 из 12): путь у них
    назван НЕ внутри фабрики, а у её ВЫЗОВА —

        `def _load(path, name): spec = spec_from_file_location(name, path)`
        `rrwc = _load(CENSUS_PATH, "…")`

    либо УМОЛЧАНИЕМ параметра (`def _load_tool(path = _TOOL)`).

    Почему фабрика опознаётся отдельно от ЗОВА: одна и та же `_load` в одной
    батарее ввозит НЕСКОЛЬКИХ приборов, и связать её имя с предметом «вообще»
    значило бы зачесть соседа за этот прибор — то есть ошибиться в сторону
    МЕНЬШЕГО населения. Поэтому здесь опознаётся только ФОРМА (какие параметры
    несут путь), а предмет спрашивается у КАЖДОГО зова отдельно.

    ЖИВОСТЬ у такой формы приходит с ЛЮБОГО из двух концов, и спрашивать надо
    оба: `_load("…", "scripts/x.py")` передаёт ГОЛЫЙ литерал (живого в нём
    нет ни одного имени), а живым путь делает соединение `REPO / rel` ВНУТРИ
    фабрики; `_load_tool(path=_TOOL)`, наоборот, внутри ничего не соединяет, а
    живым путь приходит УМОЛЧАНИЕМ. Спроси только один конец — и ровно
    половина живых батарей осталась бы невидимой (замерено на обеих).

    Возвращает: имя фабрики → (имена параметров-путей, все параметры по
    порядку, соединяет ли фабрика путь с ЖИВЫМ корнем).
    """
    out: dict[str, tuple] = {}
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        params, _defaults = _param_slots(fn)
        if not params:
            continue
        # Параметр доходит до загрузчика и ЧЕРЕЗ локальную привязку
        # (`path = REPO / rel`), поэтому происхождение засевается до
        # неподвижной точки — ровно как у живого корня. Без этого вопроса
        # фабрика `_load(name, rel)` отдавала карту «несёт путь: name», то
        # есть называла путём имя МОДУЛЯ (замерено на
        # `test_rebuildable_declaration_census.py`).
        from_param: dict[str, set[str]] = {p: {p} for p in params}
        grew = True
        while grew:
            grew = False
            for node in ast.walk(fn):
                if not isinstance(node, ast.Assign):
                    continue
                origin: set[str] = set()
                for name in _names(node.value):
                    origin |= from_param.get(name, set())
                if not origin:
                    continue
                for tgt in node.targets:
                    for name in _names(tgt):
                        if not origin <= from_param.get(name, set()):
                            from_param[name] = from_param.get(name, set()) | origin
                            grew = True
        live_in_fn: set[str] = set(live)
        grew = True
        while grew:
            grew = False
            for node in ast.walk(fn):
                if not isinstance(node, ast.Assign):
                    continue
                src = ast.unparse(node.value)
                if not ("__file__" in src or (_names(node.value) & live_in_fn)):
                    continue
                for tgt in node.targets:
                    for name in _names(tgt):
                        if name not in live_in_fn:
                            live_in_fn.add(name)
                            grew = True
        specs: dict[str, set[str]] = {}
        joins_live = False
        for node in ast.walk(fn):
            if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
                continue
            if _call_tail(node.value) != LOADER_SPEC_CALL:
                continue
            # Спрашивается СЛОТ ПУТИ, а не «любой аргумент»: у
            # `spec_from_file_location(name, location)` подпись закреплена, и
            # первый слот несёт ИМЯ МОДУЛЯ. Считать путём любой аргумент
            # значило бы зачесть за путь имя — то есть пропустить зов, у
            # которого в слоте пути стои́т сосед.
            located = _location_argument(node.value)
            if located is None:
                continue
            carried = set()
            for name in _names(located):
                carried |= from_param.get(name, set())
            if _names(located) & live_in_fn:
                joins_live = True
            if not carried:
                continue
            for tgt in node.targets:
                for name in _names(tgt):
                    specs[name] = carried
        if not specs:
            continue
        locals_mod: set[str] = set()
        for node in ast.walk(fn):
            if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
                continue
            if _call_tail(node.value) != LOADER_MODULE_CALL:
                continue
            args = list(node.value.args) + [kw.value for kw in node.value.keywords]
            if not any(_names(arg) & set(specs) for arg in args):
                continue
            for tgt in node.targets:
                locals_mod |= _names(tgt)
        if not locals_mod and not any(
                isinstance(sub, ast.Return) and isinstance(sub.value, ast.Call)
                and _is_loader_module_call(sub.value, frozenset(specs))
                for sub in ast.walk(fn)):
            continue
        if not _returns_the_module(fn, locals_mod, frozenset(specs)):
            continue
        carried_params = sorted({p for carried in specs.values() for p in carried})
        out[fn.name] = (carried_params, params, joins_live)
    return out


def _factory_call_names_subject(call: ast.Call, factory: tuple,
                                defaults: dict[str, ast.AST],
                                paths: frozenset[str], live: frozenset[str],
                                path_names: frozenset[str]) -> bool:
    """Назван ли ЭТОМУ зову фабрики путь ЭТОГО прибора В ЖИВОМ дереве.

    Вопрос задаётся ЗОВУ, а не имени фабрики: та же `_load` в той же батарее
    ввозит и соседей, и связать её имя с предметом «вообще» значило бы зачесть
    соседа за этот прибор.
    """
    carried, params, joins_live = factory[0], factory[1], factory[2]
    supplied: dict[str, ast.AST] = dict(defaults)
    for name, arg in zip(params, call.args):
        supplied[name] = arg
    for kw in call.keywords:
        if kw.arg:
            supplied[kw.arg] = kw.value
    for name in carried:
        value = supplied.get(name)
        if value is None:
            continue
        if _names_subject_path(value, paths, live, path_names):
            return True
        # Второй конец: путь назван ГОЛЫМ литералом, а живым его делает
        # соединение внутри фабрики. Без `joins_live` здесь прошла бы и
        # сцена в одноразовом каталоге, то есть мера поехала бы в сторону
        # МЕНЬШЕГО населения.
        if joins_live and any(p in ast.unparse(value) for p in paths):
            return True
    return False


def _loader_call_names_subject(call: ast.Call, paths: frozenset[str],
                               live: frozenset[str],
                               path_names: frozenset[str]) -> bool:
    """Зов `spec_from_file_location`, которому назван путь ЭТОГО прибора."""
    if _call_tail(call) != LOADER_SPEC_CALL:
        return False
    located = _location_argument(call)
    if located is None:
        return False
    return _names_subject_path(located, paths, live, path_names)


def _is_loader_module_call(call: ast.Call, specs: frozenset[str]) -> bool:
    """Зов `module_from_spec`, которому отдана спецификация ЭТОГО прибора."""
    if _call_tail(call) != LOADER_MODULE_CALL:
        return False
    args = list(call.args) + [kw.value for kw in call.keywords]
    return any(_names(arg) & specs for arg in args)


def _call_tail(call: ast.Call) -> str:
    """Последнее звено имени зова: `importlib.util.X` и `X` — один зов."""
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return ""


#: Исходы ДИНАМИЧЕСКОГО ввоза — их ЧЕТЫРЕ, и они различимы (инв. #17).
DYN_BINDS = "binds_module"      #: имя зова ЕСТЬ прибор
DYN_EXECUTES = "top_package"    #: прибор ИСПОЛНЕН, имя денотирует ВЕРХНИЙ пакет
DYN_PROBE_ONLY = "probe_only"   #: спецификация запрошена, модуль НЕ ИСПОЛНЕН
DYN_UNMEASURED = "unmeasured"   #: точечное имя НЕ ЛИТЕРАЛ — «ввоза нет» отсюда не следует

#: Зовы динамического ввоза. Ключ — ПОСЛЕДНЕЕ звено имени (`_call_tail`):
#: `importlib.import_module` и ввезённый `import_module` суть один зов.
DYN_IMPORT_CALLS = frozenset({"__import__", "import_module", "find_spec"})


#: Как добыто ТОЧЕЧНОЕ ИМЯ зова — рода ТРИ, и они различимы (инв. #17).
VIA_LITERAL = "literal"        #: литерал СТОИТ в самом зове
VIA_HOP = "module_literal"     #: имя добыто ОДНИМ ХОПОМ через модульную константу
VIA_UNRESOLVED = "unresolved"  #: имени не добыть ни одной дверью
#: Имя собрано из ПРЕФИКСА и ЗНАЧЕНИЙ ЛИСТА (ADR-1307). Род живёт здесь, у
#: двери, вместе с остальными тремя — хотя производит его ЧИТАТЕЛЬ: собрать имя
#: можно лишь зная кандидатский набор, а его дверь не знает. Своя копия ярлыка
#: у читателя стала бы вторым местом словаря — дословно предмет ADR-1305.
VIA_LEAF = "leaf_values"


#: РОД ОСТАТКА третьего исхода — ПОЛЕ двери, а не подстрока её прозы (ADR-1305).
FORM_RESOLVED = "resolved"             #: имя добыто — остатка нет вовсе
FORM_SHADOWED = "shadowed"             #: имя ЗАТЕНЕНО вложенной областью
FORM_NO_LITERAL = "no_module_literal"  #: имя БЕЗ модульного литерала
FORM_FSTRING = "fstring"               #: f-строка: префикс литерал, лист — нет
FORM_CONCAT = "concat"                 #: склейка: префикс литерал, хвост — нет
FORM_ATTRIBUTE = "attribute"           #: атрибут: ВТОРОЙ хоп через чужой модуль
FORM_SUBSCRIPT = "subscript"           #: данное из структуры
FORM_UNMEASURED = "form_unmeasured"    #: форма двери НЕ ИЗВЕСТНА — третий исход

#: Форма УЗЛА → род остатка. Узел, которого здесь нет, даёт `FORM_UNMEASURED`:
#: «я такой формы не знаю» обязано быть отличимо от «разобрано», иначе новая
#: форма молча уехала бы в чужой род (инв. #17).
_NODE_FORMS: dict[type, str] = {
    ast.JoinedStr: FORM_FSTRING,
    ast.BinOp: FORM_CONCAT,
    ast.Attribute: FORM_ATTRIBUTE,
    ast.Subscript: FORM_SUBSCRIPT,
}

#: Ярлыки родов — ЗДЕСЬ, у двери, а не у каждого читателя порознь. Своя копия
#: ярлыков стареет отдельно от источника, и читатель хвалил бы род, которого
#: больше нет (дословно предмет ADR-1305).
FORM_LABELS: dict[str, str] = {
    FORM_RESOLVED: "имя ДОБЫТО — остатка нет",
    FORM_SHADOWED: "имя ЗАТЕНЕНО вложенной областью",
    FORM_NO_LITERAL: "имя БЕЗ модульного литерала",
    FORM_FSTRING: "f-строка: префикс литерал, лист — нет",
    FORM_CONCAT: "склейка: префикс литерал, хвост — нет",
    FORM_ATTRIBUTE: "атрибут: хоп ЧЕРЕЗ чужой модуль или класс",
    FORM_SUBSCRIPT: "данное из структуры",
    FORM_UNMEASURED: "форма узла двери НЕ ИЗВЕСТНА — род НЕ ИЗМЕРЕН",
}


def remainder_form(first: ast.expr, shadowed: frozenset[str]) -> str:
    """ЕДИНСТВЕННАЯ дверь РОДА ОСТАТКА: что именно стои́т в зове вместо литерала.

    **Предмет ADR-1305.** Род остатка знала дверь — и отдавала его ПРОЗОЙ, в
    тексте причины. Читатель (`scripts/dynamic_import_battery_census.py`)
    доставал его обратно ПОДСТРОКОЙ, и иглы его таблицы были набраны под
    написание ``форма `JoinedStr```, которое правка M10 цикла #1485 сняла как
    избыточный повтор. Равенство того мутанта было ИЗМЕРЕНО на байтах СООБЩЕНИЯ
    внешней двери — и мимо: сообщение действительно не изменилось ни на байт, а
    у ЧИТАТЕЛЯ пропала игла, на которой стоял весь разбор. Замер 18.12 на
    `407a339e0`: **21 из 42** зовов остатка прибор назвал «род НЕ РАЗОБРАН
    прибором», то есть долг, объявленный в решении «НАЗВАННЫМ по родам»,
    перестал быть названным МОЛЧА и ни один сторож этого не сказал.

    Поэтому род есть ПОЛЕ, а не пересказ: читатель его ЧИТАЕТ, а не выводит
    заново. Форма узла, которой в `_NODE_FORMS` нет, даёт `FORM_UNMEASURED` —
    третий исход с названной причиной, а не ближайший похожий род.
    """
    if isinstance(first, ast.Name):
        return FORM_SHADOWED if first.id in shadowed else FORM_NO_LITERAL
    return _NODE_FORMS.get(type(first), FORM_UNMEASURED)


#: Причина, по которой литерального НАЧАЛА у остатка нет вовсе. Пустая строка
#: сюда не годится: «префикс пуст» и «префикса нет» — РАЗНЫЕ утверждения, и
#: пустой префикс допускал бы КАЖДОГО кандидата, то есть читался бы как «мера
#: ничего не сузила» вместо «мерить было нечем» (инв. #17).
PREFIX_NONE_WHY = {
    "fstring_starts_with_substitution":
        "f-строка начинается с подстановки — литерального начала нет",
    "binop_not_concat":
        "двуместная операция не склейка (`+`): литерал такого узла есть "
        "ШАБЛОН с подстановкой внутри, а не начало имени",
    "no_literal_at_all":
        "в зове нет литерального начала вовсе — узел целиком вычисляется",
}


def remainder_prefix(first: ast.expr) -> tuple[Optional[str], str]:
    """ЕДИНСТВЕННАЯ дверь ПРЕФИКСА остатка: литеральное НАЧАЛО точечного имени.

    Род остатка (`remainder_form`, ADR-1305) называет, ЧТО стои́т в зове вместо
    литерала. Два его значения — `FORM_FSTRING` и `FORM_CONCAT` — прямо говорят
    «префикс литерал, лист (хвост) — нет», и этот префикс до ADR-1306 не
    доставал НИ ОДИН читатель: он лежал в дереве разбора и в вердикт не входил
    ничем. Замер 19.12: таких зовов **16 из 42**, и кандидатский набор под их
    префиксом не спрашивался ни разу.

    **СУЗИТЬ — НЕ ЗНАЧИТ РАЗРЕШИТЬ, и это несущая половина двери.** Префикс
    ограничивает набор кандидатов СВЕРХУ: полное имя заведомо начинается с
    него, поэтому прибор, под префикс не попадающий, ввезён этим зовом быть не
    может. Обратное НЕВЕРНО: «под префиксом ровно один кандидат» привязкой НЕ
    является — лист может денотировать модуль, прибором вовсе не являющийся, и
    объявить такую пару значило бы ВЫДУМАТЬ находку (дословно урок ADR-1299, где
    ложное упоминание СНИМАЛО настоящую привязку). Дверь поэтому отдаёт ПРЕФИКС,
    а не имя, и привязок не производит ни одной.

    **`%`-шаблон префиксом НЕ является.** `"spa_core.%s" % name` несёт
    строковый литерал слева, но литерал этот — ШАБЛОН: подстановка живёт ВНУТРИ
    него, и читать его началом имени значило бы искать кандидатов под
    `spa_core.%s`. Поэтому префикс даёт только склейка (`ast.Add`), а прочие
    двуместные операции суть третий исход с названной причиной.

    Исходы ТРИ и различимы (инв. #17): префикс НАЗВАН (непустая строка) ·
    литерального начала НЕТ с названной причиной · узел такой формы двери
    НЕИЗВЕСТЕН — тоже причина, а не молчание.
    """
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        # Зов с целым литералом сюда не приходит (его разбирает сам
        # `dynamic_import_sites`), но дверь обязана отвечать и на него: своё
        # имя у такого узла ЕСТЬ целиком, и оно же его префикс.
        return first.value, ""
    if isinstance(first, ast.JoinedStr):
        lead: list[str] = []
        for value in first.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                lead.append(value.value)
                continue
            break
        if not lead:
            return None, PREFIX_NONE_WHY["fstring_starts_with_substitution"]
        return "".join(lead), ""
    if isinstance(first, ast.BinOp):
        if not isinstance(first.op, ast.Add):
            return None, PREFIX_NONE_WHY["binop_not_concat"]
        prefix, why = remainder_prefix(first.left)
        if prefix is None:
            # Причину отдаёт ЛЕВЫЙ операнд: «начала нет» у склейки есть
            # свойство именно его, и своя запасная формулировка здесь была бы
            # НЕДОСТИЖИМОЙ веткой — дверь без причины `None` не возвращает.
            return None, why
        return prefix, ""
    return None, PREFIX_NONE_WHY["no_literal_at_all"]


#: Причина, по которой ЛИСТА у остатка нет. Родов ЧЕТЫРЕ, и они различимы
#: (инв. #17): склей их — и «лист есть, да не один» читалось бы как «листа нет
#: вовсе», то есть починка искалась бы не там.
LEAF_NONE_WHY = {
    "whole_name_is_literal":
        "имя есть литерал целиком — листа нет вовсе",
    "lead_is_a_substitution":
        "подстановка стои́т ПЕРВОЙ — литерального начала нет, и листом здесь "
        "было бы ВСЁ имя",
    "more_than_one_hole":
        "НЕлитеральных звеньев больше ОДНОГО — разрешить имя можно только зная "
        "КАЖДОЕ, и ответ об одном был бы ответом о другом имени",
    "binop_not_concat":
        "двуместная операция не склейка (`+`): у шаблона с подстановкой ВНУТРИ "
        "литерала хвоста нет",
    "node_form_unknown":
        "узел такой формы двери НЕИЗВЕСТЕН — листа не назвать",
}


def remainder_leaf(first: ast.expr) -> tuple[Optional[ast.expr], str, str]:
    """ЕДИНСТВЕННАЯ дверь ЛИСТА остатка: НЕлитеральное звено точечного имени.

    **Предмет ADR-1307.** `remainder_prefix` (ADR-1306) назвал литеральное
    НАЧАЛО имени и сузил им кандидатский набор СВЕРХУ. Сузить — не значит
    разрешить, и это закреплено пробой: «под префиксом ровно один кандидат»
    привязкой НЕ является (урок ADR-1299). Разрешить зов способно только
    ЗНАЧЕНИЕ листа, и до ADR-1307 этот лист не доставал ни один читатель: он
    лежал в дереве разбора, и в вердикт не входил ничем.

    Дверь отдаёт ТРОЙКУ — узел листа · литеральный ХВОСТ после него · причину.
    Хвост нужен, чтобы полное имя собиралось из ЗНАЧЕНИЯ, а не угадывалось:
    `f"pkg.{name}_probe"` при значении `cadence` денотирует `pkg.cadence_probe`,
    и забыть хвост значило бы искать кандидата под чужим именем.

    **БОЛЬШЕ ОДНОЙ дыры — третий исход, а не «первая дыра».** Взять первую
    подстановку у `f"pkg.{a}.{b}"` значило бы ответить об имени, которого в
    зове нет: разрешив `a`, про `b` мы по-прежнему не знаем ничего, а собранное
    имя выглядело бы полным. Ошибка здесь идёт в сторону ВЫДУМАННОЙ находки,
    поэтому дверь fail-CLOSED.

    Исходы различимы (инв. #17): лист НАЗВАН · листа нет с названной причиной
    (четыре рода, `LEAF_NONE_WHY`).
    """
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        return None, "", LEAF_NONE_WHY["whole_name_is_literal"]
    if isinstance(first, ast.JoinedStr):
        lead: list[str] = []
        leaf: Optional[ast.expr] = None
        tail: list[str] = []
        for value in first.values:
            literal = (value.value
                       if isinstance(value, ast.Constant)
                       and isinstance(value.value, str) else None)
            if leaf is None:
                if literal is not None:
                    lead.append(literal)
                    continue
                if not lead:
                    return None, "", LEAF_NONE_WHY["lead_is_a_substitution"]
                leaf = (value.value if isinstance(value, ast.FormattedValue)
                        else value)
                continue
            if literal is None:
                return None, "", LEAF_NONE_WHY["more_than_one_hole"]
            tail.append(literal)
        if leaf is None:
            return None, "", LEAF_NONE_WHY["whole_name_is_literal"]
        return leaf, "".join(tail), ""
    if isinstance(first, ast.BinOp):
        if not isinstance(first.op, ast.Add):
            return None, "", LEAF_NONE_WHY["binop_not_concat"]
        # Левый операнд несёт НАЧАЛО (так его и читает `remainder_prefix`),
        # поэтому лист живёт справа. Склейка из трёх и более слагаемых отдаёт
        # ВЛОЖЕННЫЙ `BinOp` слева, и его нелитеральная половина есть вторая
        # дыра — ответ о ней даёт та же ветка «больше одной».
        prefix, _why = remainder_prefix(first.left)
        if prefix is None:
            return None, "", LEAF_NONE_WHY["more_than_one_hole"]
        right = first.right
        if isinstance(right, ast.Constant) and isinstance(right.value, str):
            return None, "", LEAF_NONE_WHY["whole_name_is_literal"]
        return right, "", ""
    return None, "", LEAF_NONE_WHY["node_form_unknown"]


#: Откуда взято ЗНАЧЕНИЕ листа — ИСТОЧНИК называется, а не умалчивается.
LEAF_SRC_FOR = "for_iterable"          #: объемлющий `for` связывает лист
LEAF_SRC_PARAMETRIZE = "parametrize"   #: лист назван `pytest.mark.parametrize`

#: Причина, по которой значения листа НЕ ИЗМЕРЕНЫ. Пять родов, и ни один не
#: схлопывается в соседний: «источника нет», «источник не перечень»,
#: «перечень не весь литеральный» и «имя связано ещё где-то» ведут к РАЗНЫМ
#: починкам, а «лист не имя» — вообще к другому вопросу.
LEAF_VALUES_WHY = {
    "leaf_is_not_a_name":
        "лист не ИМЯ — откуда у него значение, эта дверь не спрашивает",
    "no_iteration_source":
        "источника итерации НЕТ: ни объемлющего `for` по этому имени, ни "
        "`parametrize`, который его называет",
    "iterable_is_not_a_literal_sequence":
        "источник найден, но перечнем литералов НЕ является — значения не "
        "перечислить",
    "sequence_has_a_non_literal_element":
        "перечень найден, но хоть один элемент НЕ литерал — НЕПОЛНЫЙ набор "
        "исключения не даёт, а выдал бы его за полный",
    "name_is_bound_elsewhere_too":
        "имя листа связывается и ВНЕ найденного источника — какое значение у "
        "зова, этой дверью не сказать",
}


def _literal_strings_of(node: ast.expr, env: dict[str, ast.expr],
                        _hops: int = 1) -> tuple[Optional[frozenset[str]], str]:
    """Строковые значения ПЕРЕЧНЯ — целиком или не вовсе.

    Пара/кортеж внутри перечня отдаёт ПЕРВЫЙ элемент: так устроен
    `parametrize("a,b", [(…, …)])`, и спрашивают здесь именно первое имя.
    Второе и дальше листом этой двери не являются — о них отвечает ветка
    «больше одной дыры» у `remainder_leaf`.
    """
    if isinstance(node, ast.Name):
        if _hops <= 0 or node.id not in env:
            return None, LEAF_VALUES_WHY["iterable_is_not_a_literal_sequence"]
        return _literal_strings_of(env[node.id], env, _hops - 1)
    if not isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return None, LEAF_VALUES_WHY["iterable_is_not_a_literal_sequence"]
    out: set[str] = set()
    for elt in node.elts:
        if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
            out.add(elt.value)
            continue
        if isinstance(elt, (ast.Tuple, ast.List)) and elt.elts:
            head = elt.elts[0]
            if isinstance(head, ast.Constant) and isinstance(head.value, str):
                out.add(head.value)
                continue
        return None, LEAF_VALUES_WHY["sequence_has_a_non_literal_element"]
    if not out:
        return None, LEAF_VALUES_WHY["iterable_is_not_a_literal_sequence"]
    return frozenset(out), ""


def _enclosing_scope(tree: ast.AST, lineno: int) -> ast.AST:
    """САМАЯ ВНУТРЕННЯЯ функция, содержащая строку; иначе — сам модуль."""
    best: Optional[ast.AST] = None
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.lineno <= lineno <= (node.end_lineno or node.lineno):
            if best is None or node.lineno > best.lineno:  # type: ignore[attr-defined]
                best = node
    return best if best is not None else tree


def _scope_binders(scope: ast.AST, name: str) -> list[ast.AST]:
    """Узлы, связывающие имя В ЭТОЙ ОБЛАСТИ. Счёт, а не факт: единственность —
    условие того, что найденный источник и есть источник ЗОВА.

    **ОБЛАСТЬ, а не модуль — урок ADR-1299 дословно, и я воспроизвёл его внутри
    собственной починки.** Первая редакция считала связывания по ВСЕМУ модулю, и
    трал вышел ШИРЕ предмета: `module_name` связан в пяти разных функциях
    `test_phase3_migration.py`, поэтому дверь отвечала «имя связано ещё где-то»
    про зов, у которого в его собственной функции связывание РОВНО ОДНО.
    Замер на живом дереве: значений НАЗВАНО 0 из 15 — то есть ВСЯ ось молчала, и
    молчала правдоподобно. Вложенные области сюда не спускаются: `name` у
    внутренней функции есть ДРУГОЕ имя.
    """
    out: list[ast.AST] = []
    # Включения — СВОЯ область в Python 3, и `stem` у `any(… for stem in …)`
    # есть ДРУГОЕ имя. Первая редакция их не отсекала, и дверь отвечала «имя
    # связано ещё где-то» про зов, у которого в его области связывание одно
    # (замер: `test_tier_b_disabled_log_probe.py:79`). Ошибка шла в сторону
    # «НЕ ИЗМЕРЕНО», то есть тише красного теста — и потому опаснее.
    nested = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef,
              ast.GeneratorExp, ast.ListComp, ast.SetComp, ast.DictComp)
    stack: list[ast.AST] = [scope]
    while stack:
        node = stack.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(child, nested):
                continue
            stack.append(child)
        # Отсева «node есть вложенная область» здесь НЕТ намеренно: такие узлы
        # в стек не кладутся вовсе, и ветка была бы НЕДОСТИЖИМОЙ (класс #1444).
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) \
                and node.id == name:
            out.append(node)
        elif isinstance(node, ast.arg) and node.arg == name:
            out.append(node)
        elif isinstance(node, ast.ExceptHandler) and node.name == name:
            out.append(node)
        elif isinstance(node, ast.alias) \
                and (node.asname or node.name).split(".", 1)[0] == name:
            out.append(node)
    return out


def remainder_leaf_values(tree: ast.AST, leaf: ast.expr, lineno: int
                          ) -> tuple[Optional[frozenset[str]], str, str]:
    """ЗНАЧЕНИЯ листа — ОДИН ХОП до ИСТОЧНИКА ИТЕРАЦИИ (ADR-1307).

    **Почему источник именно ИТЕРАЦИИ, а не зов помощника.** Заказ называл
    первым кандидатом приём ADR-1300 — поток ПАРАМЕТРА: лист есть параметр
    объемлющей функции, значит спроси литеральные аргументы её зовов. Приём
    измерен ПРЕЖДЕ правки и на этом предмете разрешает **НОЛЬ**: из 11 зовов,
    чей лист есть параметр, полностью литеральных наборов **0** (зовов нет
    вовсе у 4, литералов нет ни одного у 5, набор НЕПОЛНЫЙ у 2), и попаданий в
    прибор поверхности — **0**. Причина названа замером, а не догадкой:
    значение приезжает к помощнику ИЗ ЦИКЛА вызывающего, то есть за ВТОРЫМ
    хопом. Мера, которой нечего разрешать, есть украшение, поэтому эта дверь её
    не содержит, а остаток назван вслух (карточка заказа, п. «следующая
    работа»).

    **Источник итерации разрешает 2 из 15, и это тоже ИЗМЕРЕНО** — ровно то,
    что мера вправе утверждать сегодня.

    **НЕПОЛНЫЙ набор значений исключения НЕ даёт.** Один нелитеральный элемент
    перечня означает, что имя, которого мы не видели, может денотировать именно
    прибор; объявить такой зов «не способным скрыть пару» значило бы снять
    привязку вердиктом, которого никто не мерил (дословно урок ADR-1299 —
    ложное имя СНИМАЕТ настоящую привязку). Поэтому исход fail-CLOSED.

    **ЕДИНСТВЕННОСТЬ связывания — условие, а не украшение.** Имя, связанное ещё
    где-то, в зове может нести ЧУЖОЕ значение; найденный `for` тогда отвечает о
    другом зове. Ошибка здесь шла бы в сторону ВЫДУМАННОЙ находки.

    Исходы различимы (инв. #17): значения НАЗВАНЫ с ИСТОЧНИКОМ · НЕ ИЗМЕРЕНЫ с
    названной причиной (пять родов, `LEAF_VALUES_WHY`).
    """
    if not isinstance(leaf, ast.Name):
        return None, "", LEAF_VALUES_WHY["leaf_is_not_a_name"]
    env = {tgt.id: node.value
           for node in getattr(tree, "body", ())
           if isinstance(node, ast.Assign)
           for tgt in node.targets if isinstance(tgt, ast.Name)}
    source: Optional[ast.expr] = None
    kind = ""
    binder: Optional[ast.AST] = None
    for node in ast.walk(tree):
        if isinstance(node, ast.For) \
                and node.lineno <= lineno <= (node.end_lineno or node.lineno):
            targets = ([node.target] if isinstance(node.target, ast.Name)
                       else list(getattr(node.target, "elts", ())))
            for tgt in targets:
                if isinstance(tgt, ast.Name) and tgt.id == leaf.id:
                    source, kind, binder = node.iter, LEAF_SRC_FOR, tgt
    if source is None:
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not (node.lineno <= lineno <= (node.end_lineno or node.lineno)):
                continue
            for dec in node.decorator_list:
                if not isinstance(dec, ast.Call) or len(dec.args) < 2:
                    continue
                if _call_tail(dec) != "parametrize":
                    continue
                argnames = dec.args[0]
                if not (isinstance(argnames, ast.Constant)
                        and isinstance(argnames.value, str)):
                    continue
                if leaf.id not in [s.strip()
                                   for s in argnames.value.split(",")]:
                    continue
                source, kind = dec.args[1], LEAF_SRC_PARAMETRIZE
                binder = next((a for a in node.args.args if a.arg == leaf.id),
                              None)
    if source is None:
        return None, "", LEAF_VALUES_WHY["no_iteration_source"]
    binders = _scope_binders(_enclosing_scope(tree, lineno), leaf.id)
    if binder is None or len(binders) != 1 or binders[0] is not binder:
        return None, kind, LEAF_VALUES_WHY["name_is_bound_elsewhere_too"]
    values, why = _literal_strings_of(source, env)
    if values is None:
        return None, kind, why
    return values, kind, ""


def module_literal_names(tree: ast.AST) -> dict[str, str]:
    """ЕДИНСТВЕННАЯ дверь ОДНОГО ХОПА: модульное имя → строковый литерал.

    Третий исход `dynamic_import_sites` объявляет честное «НЕ ИЗМЕРЕНО», когда
    точечное имя не литерал. Замер #1485 разобрал это население: из **52** зовов
    **10** держат имя в МОДУЛЬНОЙ КОНСТАНТЕ, то есть литерал лежит в ОДНОМ ХОПЕ
    (`_MODNAME = "spa_core.monitoring.subject_population_census"`), и «какой
    модуль ввезён» сказать ЕСТЬ ЧЕМ. Пар за ними три, и у ОДНОЙ дверь сегодня
    НЕ НАЗВАНА НИ ОДНА: `test_recall_road_probe.py` достаёт свой прибор ТОЛЬКО
    этим зовом, статического ввоза у неё нет — для меры класса такой пары не
    существует вовсе.

    **Имя, переприсвоенное РАЗНЫМИ литералами, однозначным НЕ является** и
    сюда не идёт: взять первое значило бы ответить о зове, которого мера не
    видела.
    """
    bound: dict[str, list[str]] = {}
    for node in getattr(tree, "body", ()):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if not (isinstance(value, ast.Constant) and isinstance(value.value, str)):
            continue
        for tgt in targets:
            if isinstance(tgt, ast.Name):
                bound.setdefault(tgt.id, []).append(value.value)
    return {name: vals[0] for name, vals in bound.items() if len(set(vals)) == 1}


def names_bound_in_nested_scopes(tree: ast.AST) -> frozenset[str]:
    """Имена, связываемые ВНУТРИ функций и классов модуля.

    Урок ADR-1299 дословно: **трал, который ШИРЕ предмета, отрицает вердикт,
    которого никто не мерил.** Модульная константа `name` и ПАРАМЕТР `name`
    у функции — разные значения, и зов внутри функции говорит о ПАРАМЕТРЕ;
    разреши такое имя по модулю — и мера приписала бы батарее прибор, которого
    та не ввозит, то есть ВЫДУМАЛА бы находку. Ровно эту форму и держит
    обратная половина ADR-1303 (`def f(name): import_module(name)`).

    Мера НАМЕРЕННО грубая и ошибается в сторону **НЕ ИЗМЕРЕНО**: имя,
    связанное хоть в одной вложенной области, хопом не разрешается нигде в
    модуле. Ложная находка здесь дороже названного долга.
    """
    out: set[str] = set()
    scopes = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
    for node in ast.walk(tree):
        if not isinstance(node, scopes):
            continue
        for inner in ast.walk(node):
            if isinstance(inner, ast.arg):
                out.add(inner.arg)
            elif isinstance(inner, ast.Name) and isinstance(inner.ctx, ast.Store):
                out.add(inner.id)
            elif isinstance(inner, ast.ExceptHandler) and inner.name:
                out.add(inner.name)
            elif isinstance(inner, ast.alias):
                out.add((inner.asname or inner.name).split(".", 1)[0])
            elif isinstance(inner, (ast.Global, ast.Nonlocal)):
                out.update(inner.names)
    return frozenset(out)


def _hop_dotted(first: ast.expr, hops: dict[str, str],
                shadowed: frozenset[str]) -> tuple[Optional[str], str]:
    """Точечное имя, добытое ОДНИМ ХОПОМ, и причина, когда добыть нечем."""
    if not isinstance(first, ast.Name):
        return None, ("хоп к модульной константе разрешает только ИМЯ, "
                      "и форма названа выше — повторять её значило бы завести "
                      "ВТОРОЙ ответ на один вопрос")
    if first.id in shadowed:
        return None, (f"`{first.id}` связывается и ВНУТРИ функции или класса — "
                      "какое значение у зова, по модулю не видно")
    if first.id in hops:
        return hops[first.id], ""
    return None, (f"`{first.id}` не связано строковым литералом на уровне модуля")


@dataclass(frozen=True)
class DynImport:
    """Один зов динамического ввоза: ЧТО ввезено и ЧЕМ стало имя зова."""

    dotted: Optional[str]
    outcome: str
    lineno: int
    why: str
    via: str = VIA_LITERAL
    #: РОД ОСТАТКА (ADR-1305) — значение, а не пересказ причины. Ярлык читается
    #: у `FORM_LABELS` той же двери; добытому имени здесь стои́т `FORM_RESOLVED`.
    form: str = FORM_RESOLVED
    #: ПРЕФИКС ОСТАТКА (ADR-1306) — литеральное НАЧАЛО точечного имени, которого
    #: в зове нет целиком. `None` ⇒ начала нет, и причина стои́т в `prefix_why`:
    #: читатель обязан РАЗЛИЧАТЬ «не сузили» и «мерить было нечем» (инв. #17).
    #: Сужение привязкой НЕ является — см. `remainder_prefix`.
    prefix: Optional[str] = None
    prefix_why: str = ""
    #: ЛИСТ ОСТАТКА (ADR-1307) — литеральный ХВОСТ после НЕлитерального звена и
    #: причина, когда листа нет. Сам узел сюда не кладётся намеренно: читателю
    #: нужны ЗНАЧЕНИЯ, а не дерево разбора, и отдать узел значило бы пригласить
    #: ВТОРУЮ копию разбора у каждого читателя порознь (предмет ADR-1305).
    leaf_tail: str = ""
    leaf_why: str = ""
    #: ЗНАЧЕНИЯ листа и их ИСТОЧНИК. `None` ⇒ НЕ ИЗМЕРЕНЫ, причина — в
    #: `leaf_values_why`: «значений нет» и «мерить было нечем» суть РАЗНЫЕ
    #: утверждения (инв. #17). Полный набор значений РАЗРЕШАЕТ зов; неполный не
    #: даёт даже исключения — см. `remainder_leaf_values`.
    leaf_values: Optional[frozenset] = None
    leaf_src: str = ""
    leaf_values_why: str = ""


def dynamic_import_sites(tree: ast.AST) -> list[DynImport]:
    """ЕДИНСТВЕННАЯ дверь ТРЕТЬЕЙ формы ввоза: точечное имя СТРОКОЙ.

    Дверей ввоза было ДВЕ — оператор `import` и загрузчик по пути (ADR-1292).
    Третья — `__import__("a.b.c", fromlist=…)` / `importlib.import_module(…)` —
    до ADR-1303 не спрашивалась НИ ОДНИМ читателем: `battery_bindings` ищет
    оператор `import`, дверь роли пути — литерал ПУТИ, и батарея, ввозящая свой
    прибор точечной СТРОКОЙ, для меры класса не существовала вовсе. До ADR-1302
    такую пару держал СЛУЧАЙНЫЙ третий исход по позиции; правка слепоту не
    создала — она сняла с неё маскировку.

    **`fromlist` — не деталь, а ПРЕДМЕТ вопроса.** `__import__("a.b.c")` без
    него возвращает ВЕРХНИЙ пакет `a`, а не `a.b.c`: прибор при этом ИСПОЛНЕН
    (привязка батареи есть), но имя зова денотирует чужой объект, и записать
    его в модульные имена значило бы объявить зовом прибора каждый зов по
    верхнему пакету. Поэтому исхода два разных, а не один.

    `find_spec` отделён от обоих: он спрашивает о СУЩЕСТВОВАНИИ модуля и НЕ
    исполняет его — привязки он не даёт, и считать его ввозом значило бы
    засчитать батарее прибор, которого она не запускала.

    Точечное имя НЕ ЛИТЕРАЛ (`f"spa_core.adapters.{name}"`, имя-переменная) ⇒
    `DYN_UNMEASURED` с названной причиной: «ввоза нет» отсюда не следует, и
    молчание сделало бы «не измерено» неотличимым от «формы нет».

    **ОДИН ХОП (ADR-1304).** Третий исход — не «имени нет», а «имени нет В ЗОВЕ»,
    и замер #1485 разобрал его население: из **52** зовов **10** держат имя в
    МОДУЛЬНОЙ КОНСТАНТЕ, то есть литерал лежит в одном хопе. Его разрешает
    ЕДИНСТВЕННАЯ дверь `module_literal_names`, и разрешённое имя идёт в ТУ ЖЕ
    логику исходов: хоп добывает ИМЯ, а `fromlist` и `find_spec` остаются
    отдельными вопросами — реши их хоп заодно, и `__import__(ИМЯ)` без
    `fromlist` снова читался бы привязкой верхнего пакета.

    **Как добыто имя — отдельный род, и родов ТРИ** (`via`: `VIA_LITERAL` ·
    `VIA_HOP` · `VIA_UNRESOLVED`): «измерено на месте», «измерено хопом» и «не
    измерено» обязаны быть различимы (инв. #17), иначе починка одного рода
    читалась бы как находка о другом.

    **РОД ОСТАТКА — ПОЛЕ `form` (ADR-1305), а не подстрока причины.** Что
    именно стои́т в зове вместо литерала, знает дверь, и отдаёт она это
    ЗНАЧЕНИЕМ (`remainder_form`, ярлыки — `FORM_LABELS`). Прежде читатель
    доставал род обратно подстрокой из `why`, и правка формулировки сняла
    разбор у 21 зова из 42 МОЛЧА: «род НАЗВАН» и «род есть в тексте, который
    кто-то ещё распарсит» — РАЗНЫЕ утверждения.
    """
    out: list[DynImport] = []
    hops = module_literal_names(tree)
    shadowed = names_bound_in_nested_scopes(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        tail = _call_tail(node)
        if tail not in DYN_IMPORT_CALLS or not node.args:
            continue
        first = node.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            dotted, via = first.value, VIA_LITERAL
        else:
            dotted, hop_why = _hop_dotted(first, hops, shadowed)
            via = VIA_HOP
            if dotted is None:
                prefix, prefix_why = remainder_prefix(first)
                leaf, leaf_tail, leaf_why = remainder_leaf(first)
                # Значения спрашиваются ТОЛЬКО у названного листа: у зова без
                # листа «значений нет» было бы ответом о вопросе, который не
                # задавался (инв. #17).
                if leaf is None:
                    values, leaf_src, values_why = None, "", ""
                else:
                    values, leaf_src, values_why = remainder_leaf_values(
                        tree, leaf, node.lineno)
                out.append(DynImport(
                    None, DYN_UNMEASURED, node.lineno,
                    f"`{tail}` по имени, которое НЕ ЛИТЕРАЛ "
                    f"({type(first).__name__}) — какой модуль ввезён, не "
                    f"сказано: {hop_why}", via=VIA_UNRESOLVED,
                    form=remainder_form(first, shadowed),
                    prefix=prefix, prefix_why=prefix_why,
                    leaf_tail=leaf_tail, leaf_why=leaf_why,
                    leaf_values=values, leaf_src=leaf_src,
                    leaf_values_why=values_why))
                continue
        if tail == "find_spec":
            out.append(DynImport(
                dotted, DYN_PROBE_ONLY, node.lineno,
                f"`find_spec({dotted!r})` спрашивает СУЩЕСТВОВАНИЕ — "
                "модуль не исполнен, привязки нет", via=via))
            continue
        # `fromlist` у `__import__` идёт ТРЕТЬИМ позиционным после globals и
        # locals, то есть четвёртым аргументом; у `import_module` его нет вовсе.
        has_fromlist = (any(kw.arg == "fromlist" for kw in node.keywords)
                        or len(node.args) >= 4)
        hop_note = "" if via == VIA_LITERAL else " (имя добыто ОДНИМ ХОПОМ)"
        if tail == "import_module" or has_fromlist or "." not in dotted:
            out.append(DynImport(
                dotted, DYN_BINDS, node.lineno,
                f"`{tail}({dotted!r}…)` отдаёт САМ модуль — имя зова есть "
                f"прибор{hop_note}", via=via))
        else:
            out.append(DynImport(
                dotted, DYN_EXECUTES, node.lineno,
                f"`{tail}({dotted!r})` без `fromlist` отдаёт ВЕРХНИЙ пакет "
                f"`{dotted.split('.', 1)[0]}` — прибор исполнен, имя "
                f"чужое{hop_note}", via=via))
    return out


def dynamic_import_bindings(tree: ast.AST, keys: frozenset[str]) -> set[str]:
    """Модульные имена, под которыми батарея держит ДИНАМИЧЕСКИ ввезённый прибор.

    Исход `DYN_EXECUTES` сюда НЕ идёт намеренно: прибор им исполнен, но имя
    денотирует верхний пакет (см. `dynamic_import_sites`). Привязку батареи он
    тем не менее даёт — её выдаёт `batteries_of`, и это РАЗНЫЕ утверждения.

    Имя, добытое ОДНИМ ХОПОМ (`via == VIA_HOP`), сюда идёт наравне с литералом:
    `mod = import_module(_MODNAME)` держит прибор под именем `mod` ровно так же,
    как держал бы его литерал. Род добычи печатается, но привязку он не судит —
    судит её ИСХОД (ADR-1304).
    """
    sites = {site.lineno for site in dynamic_import_sites(tree)
             if site.outcome == DYN_BINDS and site.dotted in keys}
    if not sites:
        return set()
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if not (isinstance(value, ast.Call) and value.lineno in sites):
            continue
        for tgt in targets:
            for name in _names(tgt):
                # Голое `self` привязкой НЕ является — та же причина, что у
                # загрузчика: `is_instrument_call` судит по ГОЛОВЕ точечного
                # имени, и зовом прибора стал бы каждый `self.assertEqual`.
                if name != "self":
                    out.add(name)
    return out


def battery_bindings(tree: ast.AST, keys: frozenset[str]) -> tuple[set[str], set[str]]:
    """Имена, через которые батарея зовёт прибор: модульные и поимённые.

    Дверей ввоза ТРИ — оператор `import`, ЗАГРУЗЧИК по пути (ADR-1292) и
    ДИНАМИЧЕСКИЙ ввоз точечной строкой (ADR-1303). Все три отдают МОДУЛЬНОЕ
    имя: ни загрузчик, ни `__import__` по построению не умеют внести в батарею
    отдельную функцию.
    """
    mods: set[str] = set()
    funcs: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in keys:
                    mods.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if base in keys:
                for alias in node.names:
                    funcs.add(alias.asname or alias.name)
            for alias in node.names:
                if f"{base}.{alias.name}" in keys:
                    mods.add(alias.asname or alias.name)
    mods |= loader_bindings(tree, keys)
    mods |= dynamic_import_bindings(tree, keys)
    return mods, funcs


def _dotted(func: ast.AST) -> str:
    chain: list[str] = []
    node = func
    while isinstance(node, ast.Attribute):
        chain.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        chain.append(node.id)
    return ".".join(reversed(chain))


def path_occurrences_in_call(call: ast.Call,
                             path_strs: frozenset[str]) -> list[ast.Constant]:
    """Вхождения литерала-пути В АРГУМЕНТАХ зова.

    Голова зова — ДРУГОЙ вопрос (ввезённое имя прибора), и смешивать их нельзя:
    имя в голове говорит «это и есть прибор», а литерал в аргументе сам о своей
    роли не говорит ничего — её решает ПОЗИЦИЯ.
    """
    out: list[ast.Constant] = []
    for arg in list(call.args) + [kw.value for kw in call.keywords]:
        for sub in ast.walk(arg):
            if isinstance(sub, ast.Constant) and isinstance(sub.value, str) \
                    and sub.value in path_strs:
                out.append(sub)
    return out


def instrument_call_role(call: ast.Call, mods: set[str], funcs: set[str],
                         path_strs: frozenset[str], *,
                         scope: Optional[ast.AST] = None,
                         par: Optional[dict] = None) -> tuple[str, str]:
    """РОЛЬ ЗОВА: зовёт ли он прибор — и ЧЕМ для этого зова является путь.

    ВТОРОЙ САЙТ класса ADR-1295 (ADR-1296). Первая дверь (`battery_path_role`)
    стои́т РАНЬШЕ и судит ПРИВЯЗКУ батареи целиком; внутри уже привязанной
    батареи вопрос о роли ЗОВА до ADR-1296 не задавался ни разу, и зов
    объявлялся зовом прибора по ВХОЖДЕНИЮ литерала пути в subtree ЛЮБОГО
    аргумента. Замер #1474: таких зовов 177 у 34 адресатов, и среди них
    `self.assertIn` 13 · `self.assertEqual` 11 · `self.assertNotIn` 8 — то есть
    утверждение О ПУТИ читалось так же, как `subprocess.run` ПО ПУТИ.

    Роль решает ЕДИНСТВЕННАЯ дверь `path_literal_role` — та же, что у привязки:
    разойдись копии, один вопрос получил бы ДВА ответа, и зов проходил бы через
    тот, чьё имя короче набрать (урок цикла #274).

    **ГОРИЗОНТ разбора — ВХОД `scope`, и умолчание НАЗЫВАЕТСЯ (ADR-1297).** До
    #1478 цепь родителей строилась от САМОГО ЗОВА, и обоснование звучало так:
    «вопрос „чем путь является ДЛЯ ЭТОГО ЗОВА“ целиком живёт внутри его
    поддерева, а привязка к имени (`ast.Assign`) внутри выражения зова
    невозможна по грамматике». Про ПРИВЯЗКУ это верно — и ровно поэтому ветка
    `ast.Assign` двери была для ЭТОГО читателя НЕДОСТИЖИМА, а роль СТРОИТЕЛЯ
    пути (`os.path.join`, `str`, `open`) решается ВЫШЕ зова: цепь
    `tool = os.path.join(root, rel); subprocess.run([…, tool])` целиком лежит
    за горизонтом.

    Цена горизонта ИЗМЕРЕНА (замер #1478, живое дерево, 160 зовов): при
    горизонте-зове неразобранных **84**, и **65** из них — ровно
    `HORIZON_EXHAUSTED`. Назови горизонтом ДЕРЕВО батареи — разрешаются **27**
    (25 инструмент, 2 упоминание), и НИ ОДИН зов не меняет роль в другую
    сторону: вилка населения ADR-1296 **29 … 113** сужается до **31 … 88**.

    Исходов у самого горизонта ТРИ, и они различимы (инв. #17): горизонт НАЗВАН
    и зов в нём есть · горизонт НЕ НАЗВАН (третий исход несёт приписку
    `HORIZON_UNNAMED`) · горизонт назван, но зова не содержит
    (`HORIZON_MISSES_THE_CALL`) — молчаливый откат к горизонту-зову ответил бы о
    горизонте, которого вызывающий не называл.

    **ГОРИЗОНТ — это `scope`; `par` — КЭШ его карты родителей, и без `scope` он
    НЕ ПРИНИМАЕТСЯ.** Прими карту дерева при неназванном горизонте — и цепь
    поехала бы ВЫШЕ зова, а причина осталась бы причиной НЕназванного горизонта:
    поведение названного горизонта под вывеской неназванного, то есть ровно та
    неразличимость, против которой написан инв. #17.

    Исходов ТРИ, и третий не склеен с ответом (инв. #17): `ROLE_TOOL` —
    инструмент · `ROLE_MENTION` — путь лежит ДАННЫМ · `ROLE_UNREAD` — позиция
    НЕ РАЗОБРАНА, и она зов прибором СЧИТАТЬ ПРОДОЛЖАЕТ, держа ВЕРХ вилки.
    Снять её значило бы выдать «не измерено» за «упоминание» и потерять
    СЕРЕДИНУ — строителей пути (`os.path.join` 40 в замере #1474), через
    которых идёт честная цепь `tool = root / rel; subprocess.run([…, tool])`.
    """
    func = call.func
    if isinstance(func, ast.Attribute):
        dotted = _dotted(func)
        head = dotted.split(".")[0]
        if dotted in mods or head in mods or ".".join(dotted.split(".")[:-1]) in mods:
            return ROLE_TOOL, f"ввезённое имя прибора в голове зова {dotted}"
    if isinstance(func, ast.Name) and func.id in funcs:
        return ROLE_TOOL, f"ввезённая функция прибора в голове зова {func.id}"
    hits = path_occurrences_in_call(call, path_strs)
    if not hits:
        return ROLE_MENTION, CALL_NAMES_NOTHING
    horizon: ast.AST = call if scope is None else scope
    if scope is None:
        # КАРТА БЕЗ ГОРИЗОНТА НЕ ПРИНИМАЕТСЯ. Прими её — и цепь поехала бы ВЫШЕ
        # зова (карта-то от дерева), а причина осталась бы причиной НЕназванного
        # горизонта: поведение названного горизонта под вывеской неназванного.
        # `par` есть КЭШ карты НАЗВАННОГО горизонта, а не сам горизонт.
        par = _role_parents(call)
    elif par is None:
        par = _role_parents(horizon)
    elif call not in par:
        return ROLE_UNREAD, HORIZON_MISSES_THE_CALL
    roles = [path_literal_role(horizon, par, lit) for lit in hits]
    for role, why in roles:
        if role == ROLE_TOOL:
            return ROLE_TOOL, why
    for role, why in roles:
        if role == ROLE_UNREAD:
            if scope is None and why in (HORIZON_EXHAUSTED,
                                         HORIZON_EXHAUSTED_IN_CONTAINER):
                # Приписка идёт ТОЛЬКО причинам самого горизонта: «аргумент
                # чужого зова `_load`» неразобран по СВОЕЙ причине, и назвать
                # его горизонтом значило бы обещать починку, которой вход не
                # даёт (замер #1478: таких 19 из 84).
                return ROLE_UNREAD, f"{why} — {HORIZON_UNNAMED}"
            return ROLE_UNREAD, why
    return ROLE_MENTION, roles[0][1]


def is_instrument_call(call: ast.Call, mods: set[str], funcs: set[str],
                       path_strs: frozenset[str], *,
                       scope: Optional[ast.AST] = None,
                       par: Optional[dict] = None) -> bool:
    """Зовёт ли `call` прибор. Тонкая обёртка над ЕДИНСТВЕННОЙ дверью роли.

    Арность и форма ответа НЕ ТРОНУТЫ: у имени два внешних читателя
    (`spa_core/monitoring/probe_candidate_root_census.py`,
    `spa_core/tests/test_probe_candidate_root_census.py`), и они получают
    починку тем же зовом, не меняя ни строки. `ROLE_UNREAD` остаётся «да» —
    третий исход привязку НЕ СНИМАЕТ (инв. #17).

    ГОРИЗОНТ (`scope`/`par`, ADR-1297) пробрасывается КАК ЕСТЬ и своего
    умолчания не заводит: второе умолчание на один вопрос означало бы, что
    обёртка и дверь отвечают о РАЗНЫХ горизонтах под одним словом.
    """
    return instrument_call_role(call, mods, funcs, path_strs,
                                scope=scope, par=par)[0] != ROLE_MENTION


def subject_live_default_funcs(subject_source: str) -> frozenset[str]:
    """Функции прибора, чей корень ПО УМОЛЧАНИЮ есть живое дерево.

    Без этого вопроса форма теряла известного члена: `_telegram_doors` зовут
    `doors.scan_repo()` БЕЗ аргументов, а живой корень берётся умолчанием
    самого прибора (`root = root or REPO_ROOT`, где `REPO_ROOT` происходит от
    `__file__`). Утверждать за прибор, что умолчание живое, нельзя — поэтому
    умолчание ЧИТАЕТСЯ у него, а не предполагается.
    """
    try:
        tree = ast.parse(subject_source)
    except (SyntaxError, UnicodeDecodeError):
        return frozenset()
    live = live_root_names(tree)
    if not live:
        return frozenset()
    out: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body_names: set[str] = set()
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name):
                body_names.add(sub.id)
        if body_names & live:
            out.add(node.name)
    return frozenset(out)


def is_live_call(call: ast.Call, live: frozenset[str],
                 live_default_funcs: frozenset[str] = frozenset(),
                 disposable: frozenset[str] = frozenset()) -> bool:
    """Назван ли прибору ЖИВОЙ корень — аргументом либо его же умолчанием.

    Зов без живого аргумента живым считается ТОЛЬКО тогда, когда умолчание
    прочитано у самого прибора (`live_default_funcs`). Пустой перечень
    умолчаний ⇒ такой зов живым НЕ считается: подставить за прибор ответ
    значило бы выдать предположение за замер.
    """
    args = list(call.args) + [kw.value for kw in call.keywords]
    for arg in args:
        if _names(arg) & disposable or _DISPOSABLE.search(ast.unparse(arg)):
            return False
    for arg in args:
        if _names(arg) & live:
            return True
        if "__file__" in ast.unparse(arg):
            return True
    if not live_default_funcs:
        return False
    func = call.func
    name = func.attr if isinstance(func, ast.Attribute) else (
        func.id if isinstance(func, ast.Name) else None)
    return bool(name) and name in live_default_funcs


def _helpers_reaching_instrument(tree: ast.AST, mods: set[str], funcs: set[str],
                                 path_strs: frozenset[str],
                                 live: frozenset[str],
                                 live_defaults: frozenset[str] = frozenset(),
                                 disposable: frozenset[str] = frozenset(),
                                 makers: frozenset[str] = frozenset()
                                 ) -> frozenset[str]:
    """Помощники файла, через которых идёт ЖИВОЙ зов прибора.

    Без этого шага терялся известный член: сцену и зов строит помощник
    (`_scene(...)`, `self._probe(...)`), а тест видит только его имя. Засев
    идёт до неподвижной точки — помощник помощника тоже дверь.
    """
    reach: set[str] = set()
    changed = True
    # ГОРИЗОНТ роли — ДЕРЕВО, которое помощник и так держит (ADR-1297): роль
    # строителя пути решается ВЫШЕ зова, и горизонт-зов терял её молча.
    par = _role_parents(tree)
    while changed:
        changed = False
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name.startswith("test_") or node.name in reach:
                continue
            own_disposable = disposable_names(node, disposable, makers)
            own_live = live_root_names(node, live, own_disposable)
            for call in ast.walk(node):
                if not isinstance(call, ast.Call):
                    continue
                direct = is_instrument_call(call, mods, funcs, path_strs,
                                            scope=tree, par=par) \
                    and is_live_call(call, own_live, live_defaults, own_disposable)
                via = _calls_name(call, reach)
                if direct or via:
                    reach.add(node.name)
                    reach.add("self." + node.name)
                    changed = True
                    break
    return frozenset(reach)


class _ClsAsSelf(ast.NodeTransformer):
    """`cls.<имя>` → `self.<имя>`: две формы одной привязки.

    `setUpClass` ставит атрибут на `cls`, а тест читает его через `self` —
    харнесс отдаёт ему ОДНО И ТО ЖЕ значение. Пока две формы считались разными
    именами, засев подготовки не доходил до тела теста ни одним именем.
    """

    def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
        self.generic_visit(node)
        if isinstance(node.value, ast.Name) and node.value.id == "cls":
            node.value = ast.Name(id="self", ctx=node.value.ctx)
        return node


def _fixture_as_self(fn: ast.AST) -> ast.AST:
    """КОПИЯ подготовки в форме `self.…`.

    Копия, а не правка узла на месте: то же дерево разбирают ещё и другие оси
    (живой корень, одноразовость, помощники), и правка на месте изменила бы их
    ответ — ровно та ловушка «контейнер привязкой НЕ является» (#477), только с
    другой стороны.
    """
    return _ClsAsSelf().visit(copy.deepcopy(fn))


def _attr_forms(names: Iterable[str]) -> frozenset[str]:
    """Имена тела класса — ВМЕСТЕ с их атрибутной формой.

    Привязка, стоящая в теле класса (`box = tempfile.mkdtemp()`), доступна
    методу ТОЛЬКО через атрибут (`cls.box` / `self.box`), а это ДРУГОЕ имя.
    Пока две формы считались разными, одноразовость и живость, объявленные в
    теле класса, до разбора подготовки НЕ ДОХОДИЛИ: зов
    `tc.scan_repo(cls.box)` по tempfile-каталогу объявлялся живым через
    умолчание прибора. Нашла это РАЗЛИЧАЮЩАЯ сцена собственной батареи ДО
    доставки (`…disposable_bound_in_the_class_body…`), а не рассуждение.
    """
    bare = {name for name in names if "." not in name}
    return frozenset(set(names) | {"self." + name for name in bare})


def _class_fixture_seeds(tree: ast.AST, mods: set[str], funcs: set[str],
                         path_strs: frozenset[str], mod_live: frozenset[str],
                         mod_disposable: frozenset[str], makers: frozenset[str],
                         helpers: frozenset[str],
                         live_defaults: frozenset[str] = frozenset(),
                         ) -> dict[ast.AST, frozenset[str]]:
    """Для каждого теста — АТРИБУТЫ, помеченные живым ответом в подготовке.

    Вопрос, который закрывает этот засев (G1044 п. 1, ADR-1057): «зовёт ли
    батарея прибор на ЖИВОМ дереве» — свойство БАТАРЕИ, а не отдельного тела
    `test_*`. Харнесс гарантирует, что `setUpClass` отработал до КАЖДОГО теста
    класса, поэтому живой зов в ней есть такой же живой зов; ограничение
    префиксом `test_` было артефактом засева, и из-за него форма требовала от
    каждого теста СВОЕГО зова — то есть сама производила род обморока по стенным
    часам (цена замерена ADR-1056: ×3 против ×1, 541.4 с против 181.2 с).

    Вывозятся ТОЛЬКО имена вида `self.<имя>`: локальная переменная подготовки
    телу теста не видна, и считать её привязкой значило бы объявить пробой то,
    чего тест прочитать не может.

    ГРАНИЦА, названная вслух: подготовка МОДУЛЯ (`setUpModule`) и помощник
    класса, читающий атрибут подготовки, этим засевом не прослеживаются — ось
    есть ПОВЕРХНОСТЬ, и ошибка её идёт в сторону БОЛЬШЕГО населения (та же
    граница, что у засева помощников).
    """
    seeds: dict[ast.AST, frozenset[str]] = {}
    for cls_node in ast.walk(tree):
        if not isinstance(cls_node, ast.ClassDef):
            continue
        tests = [item for item in cls_node.body
                 if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and item.name.startswith("test_")]
        if not tests:
            continue
        cls_disposable = disposable_names(cls_node, mod_disposable, makers)
        cls_live = live_root_names(cls_node, mod_live, cls_disposable)
        seed: set[str] = set()
        for item in cls_node.body:
            if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if item.name not in FIXTURE_METHODS:
                continue
            fixture = _fixture_as_self(item)
            fx_disposable = disposable_names(
                fixture, _attr_forms(cls_disposable), makers)
            fx_live = live_root_names(
                fixture, _attr_forms(cls_live), fx_disposable)
            tainted = _tainted_by_live_answer(
                fixture, mods, funcs, path_strs, fx_live, helpers,
                live_defaults, fx_disposable)
            seed |= {name for name in tainted if name.startswith("self.")}
        if not seed:
            continue
        frozen = frozenset(seed)
        for item in tests:
            seeds[item] = frozen
    return seeds


def _calls_name(call: ast.Call, names: Iterable[str]) -> bool:
    func = call.func
    names = set(names)
    if isinstance(func, ast.Name) and func.id in names:
        return True
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) \
            and func.value.id == "self" and ("self." + func.attr) in names:
        return True
    return False


# ───────────────────────────── проба в одной батарее ─────────────────────────


@dataclass(frozen=True)
class Probe:
    """Найденная проба: адрес, форма имени члена и дверь."""

    battery: str
    test: str
    item_form: str
    item: str
    assertion: str


def _test_scopes(tree: ast.AST, mod_live: frozenset[str],
                 mod_disposable: frozenset[str],
                 makers: frozenset[str] = frozenset()):
    """Тест-функции дерева вместе с ОБЪЕМЛЮЩИМИ привязками корня.

    Уровни три — модуль, тело класса, сама функция, — и объемлющий уровень
    наследуется, а не пересчитывается по всему файлу: имя `root` соседнего
    теста к этому тесту отношения не имеет.
    """
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            cls_disposable = disposable_names(node, mod_disposable, makers)
            cls_live = live_root_names(node, mod_live, cls_disposable)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                        and item.name.startswith("test_"):
                    out.append((item, cls_live, cls_disposable))
    for item in getattr(tree, "body", []):
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and item.name.startswith("test_"):
            out.append((item, mod_live, mod_disposable))
    return out


def probes_in_battery(source: str, battery_rel: str, subject_rel: str,
                      subject_source: str = "", *,
                      root: "pathlib.Path | str") -> list[Probe]:
    """Пробы «ЖИВОЕ дерево + ИЗВЕСТНЫЙ член» в ОДНОЙ батарее.

    Поднимается SyntaxError/UnicodeDecodeError наружу — молча вернуть пустой
    список значило бы выдать НЕ ИЗМЕРЕНО за «пробы нет» (инв. #17).

    `root` — СУДИМОЕ дерево, и умолчания у него нет НАМЕРЕННО: форма
    `ITEM_DOTTED_MODULE` признаётся провенансом (`names_a_module`), а читатель
    с молчаливым умолчанием спрашивал бы о модуле не то дерево, которое судит,
    и о подмене никому бы не сказал (ADR-796).
    """
    tree = ast.parse(source)
    base = pathlib.Path(root)

    def in_tree(literal: str) -> bool:
        return names_a_module(base, literal)

    keys = subject_keys(subject_rel)
    mods, funcs = battery_bindings(tree, keys)
    path_strs = frozenset({subject_rel, pathlib.PurePath(subject_rel).name})
    makers = helpers_making_disposable(tree)
    mod_disposable = disposable_names(tree, makers=makers)
    mod_live = live_root_names(tree, disposable=mod_disposable)
    live_defaults = subject_live_default_funcs(subject_source)
    role_par = _role_parents(tree)
    helpers = _helpers_reaching_instrument(tree, mods, funcs, path_strs, mod_live,
                                           live_defaults, mod_disposable, makers)
    seeds = _class_fixture_seeds(tree, mods, funcs, path_strs, mod_live,
                                 mod_disposable, makers, helpers, live_defaults)

    found: list[Probe] = []
    for fn, outer_live, outer_disposable in _test_scopes(tree, mod_live,
                                                         mod_disposable, makers):
        disposable = disposable_names(fn, outer_disposable, makers)
        live = live_root_names(fn, outer_live, disposable)
        tainted = _tainted_by_live_answer(fn, mods, funcs, path_strs, live, helpers,
                                          live_defaults, disposable,
                                          seed=seeds.get(fn, frozenset()),
                                          scope=tree, par=role_par)
        if not tainted:
            continue
        declared_vars = declared_loop_vars(fn)
        for node in ast.walk(fn):
            claim = _assertion_parts(node)
            if claim is None:
                continue
            if not (_names(claim) & tainted):
                continue
            form = _item_form_outside_answer(claim, tainted, declared_vars,
                                             in_tree)
            if form is None:
                continue
            found.append(Probe(
                battery=battery_rel, test=fn.name, item_form=form,
                item=_first_item_text(claim, tainted, declared_vars, in_tree),
                assertion=ast.unparse(node)[:160]))
            break
    return found


def _tainted_by_live_answer(fn: ast.AST, mods: set[str], funcs: set[str],
                            path_strs: frozenset[str], live: frozenset[str],
                            helpers: frozenset[str],
                            live_defaults: frozenset[str] = frozenset(),
                            disposable: frozenset[str] = frozenset(),
                            seed: frozenset[str] = frozenset(),
                            *, scope: Optional[ast.AST] = None,
                            par: Optional[dict] = None) -> frozenset[str]:
    """Имена теста, чьё значение происходит от ЖИВОГО ответа прибора.

    Засев до неподвижной точки: ответ переливают через словарь, срез, помощника
    и распаковку, и мера «имя стои́т прямо в зове» теряла известных членов.

    `seed` — имена, УЖЕ помеченные живым ответом ВНЕ тела теста: атрибуты,
    поставленные классовой подготовкой (`_class_fixture_seeds`). Без них зов,
    стоящий в `setUpClass`, пробой не считался, хотя харнесс гарантирует его
    до каждого теста класса (ADR-1057).
    """
    tainted: set[str] = set(seed)
    changed = True
    while changed:
        changed = False
        for node in ast.walk(fn):
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and node.value is not None:
                targets, value = [node.target], node.value
            elif isinstance(node, ast.withitem) and node.optional_vars is not None:
                targets, value = [node.optional_vars], node.context_expr
            elif isinstance(node, (ast.For, ast.comprehension)):
                targets, value = [node.target], node.iter
            else:
                continue
            seeded = False
            for call in ast.walk(value):
                if not isinstance(call, ast.Call):
                    continue
                if is_instrument_call(call, mods, funcs, path_strs,
                                      scope=scope, par=par) \
                        and is_live_call(call, live, live_defaults, disposable):
                    seeded = True
                    break
                if _calls_name(call, helpers):
                    seeded = True
                    break
            if not seeded and (_names(value) & tainted):
                seeded = True
            if not seeded:
                continue
            for tgt in targets:
                for name in _names(tgt):
                    if name not in tainted:
                        tainted.add(name)
                        changed = True
    return frozenset(tainted)


def _assertion_parts(node: ast.AST) -> Optional[ast.AST]:
    """Выражение утверждения, если `node` — утверждение. Иначе None."""
    if isinstance(node, ast.Assert):
        return node.test
    if isinstance(node, ast.Call):
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else (
            func.id if isinstance(func, ast.Name) else None)
        if name in _ASSERT_METHODS and node.args:
            return ast.Tuple(elts=list(node.args), ctx=ast.Load())
    return None


def _item_form_outside_answer(claim: ast.AST, tainted: frozenset[str],
                              declared_vars: frozenset[str],
                              in_tree) -> Optional[str]:
    """Форма имени члена, НЕ происходящего от ответа прибора.

    Условие «не из ответа» несущее: сверять ответ прибора с его же ответом —
    известный класс дефекта (ADR-913), и такая проба известного члена НЕ
    предъявляет.

    `in_tree` — дверь провенанса для формы `ITEM_DOTTED_MODULE`: вызываемое,
    отвечающее «называет ли этот литерал модуль СУДИМОГО дерева». Умолчания у
    него нет НАМЕРЕННО (урок «два умолчания на один вопрос делают одно
    МЁРТВЫМ»): читатель, не назвавший дерева, спросил бы о форме у чужого
    графа и не узнал бы об этом.
    """
    for sub in ast.walk(claim):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            if _PATH_ITEM.match(sub.value) or "/" in sub.value:
                return ITEM_PATH
            if _UPPER_ITEM.match(sub.value):
                return ITEM_UPPER
            if in_tree(sub.value):
                return ITEM_DOTTED_MODULE
    for sub in ast.walk(claim):
        if isinstance(sub, ast.Name) and sub.id in declared_vars \
                and sub.id not in tainted:
            return ITEM_DECLARED
    for sub in ast.walk(claim):
        name = None
        if isinstance(sub, ast.Attribute):
            name = sub.attr
        elif isinstance(sub, ast.Subscript) and isinstance(sub.slice, ast.Constant) \
                and isinstance(sub.slice.value, str):
            name = sub.slice.value
        if name and _DECLARED_SLOT.search(name) and (_names(sub) & tainted):
            return ITEM_DECLARED_SLOT
    return None


def _first_item_text(claim: ast.AST, tainted: frozenset[str],
                     declared_vars: frozenset[str], in_tree) -> str:
    """ИМЯ члена, предъявленного утверждением — то же, о чём вынесен вердикт.

    `in_tree` тот же, что у `_item_form_outside_answer`, и это не вежливость:
    читатель, знающий формы шире вердикта, назвал бы ИМЕНЕМ ЧЛЕНА литерал, по
    которому форма не признана, — то есть отчёт спорил бы с вердиктом.
    """
    for sub in ast.walk(claim):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and (
                _PATH_ITEM.match(sub.value) or "/" in sub.value
                or _UPPER_ITEM.match(sub.value) or in_tree(sub.value)):
            return sub.value
    for sub in ast.walk(claim):
        if isinstance(sub, ast.Name) and sub.id in declared_vars:
            return sub.id
    for sub in ast.walk(claim):
        if isinstance(sub, ast.Attribute) and _DECLARED_SLOT.search(sub.attr) \
                and (_names(sub) & tainted):
            return sub.attr
        if isinstance(sub, ast.Subscript) and isinstance(sub.slice, ast.Constant) \
                and isinstance(sub.slice.value, str) \
                and _DECLARED_SLOT.search(sub.slice.value) and (_names(sub) & tainted):
            return sub.slice.value
    return ""


# ───────────────────────────── батареи прибора ───────────────────────────────


def battery_files(repo_root: pathlib.Path) -> list[str]:
    """Файлы батарей ОБЪЯВЛЕННЫХ каталогов. Пустой список — отказ."""
    out: list[str] = []
    for rel in BATTERY_DIRS:
        base = repo_root / rel
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("test_*.py")):
            out.append(str(path.relative_to(repo_root)))
    if not out:
        raise Refused(
            f"батарей не найдено ни в одном объявленном каталоге под {repo_root}: "
            f"{', '.join(BATTERY_DIRS)} — «пробы нет» о таком дереве утверждать нечем")
    return out


def _role_call_kind(call: ast.Call) -> str:
    """Род зова: бегун · утверждение · строитель · ЧИТАТЕЛЬ байтов · ПЕРЕЧИСЛИТЕЛЬ · чужой.

    Читатель отделён от строителя (ADR-1298): оба несут значение дальше, но
    строитель несёт ПУТЬ, а читатель — БАЙТЫ, и бегун над ними означает РАЗНОЕ.
    ПЕРЕЧИСЛИТЕЛЬ отделён от обоих (ADR-1299): он не объявляет род значения, а
    НАСЛЕДУЕТ его — элемент `ast.walk(tree)` есть содержимое, элемент
    `Path(x).walk()` есть путь, и один и тот же хвост имени здесь ни о чём не
    свидетельствует.
    """
    dotted = _dotted(call.func)
    tail = dotted.rsplit(".", 1)[-1] if dotted else ""
    head = dotted.split(".", 1)[0] if dotted else ""
    if tail in RUNNER_CALLS and (
            head in RUNNER_HEADS
            or "." not in dotted
            or tail in {"spec_from_file_location", "SourceFileLoader", "run_path"}):
        return "runner"
    if tail in _ASSERT_METHODS:
        return "assert"
    if tail in CONTENT_CALLS:
        return "content"
    if tail in TRAVERSAL_CALLS:
        return "traverse"
    if tail in BUILDER_CALLS:
        return "builder"
    return "foreign"


def file_door_direction(call: ast.Call, node: ast.AST) -> tuple[Optional[str], str]:
    """НАПРАВЛЕНИЕ вхождения `node` у ФАЙЛОВОЙ двери `call` (ADR-1302).

    Возвращает ЧЕТЫРЕ различимых исхода, и четвёртый не склеен с остальными
    (инв. #17):

    * `DIR_SOURCE` — путь стои́т ИСТОЧНИКОМ настоящих байтов прибора;
    * `DIR_SINK` — путь стои́т МЕСТОМ, куда сцена пишет свои байты;
    * `DIR_UNNAMED` — дверь файловая, а направления у этого вхождения НЕТ либо
      оно НЕ ИЗМЕРЕНО, и причина НАЗВАНА (`why`);
    * `None` — вопрос этой двери НЕ ЗАДАЁТСЯ (зов файловой дверью не является
      либо это `open` на ЧТЕНИЕ), и прежний разбор идёт как шёл. `why` при этом
      ПУСТ: «вопрос не задан» и «задан, ответа нет» — разные наблюдения.

    Дверь ОДНА на ОБА сайта разбора (`path_literal_role` и `_role_of_name`):
    своя копия означала бы «половину починки, оставившую второй сайт» — ровно
    тот дефект, который ADR-1300 поймал на потоке параметра.

    **Слот спрашивается ПОДДЕРЕВОМ, а не номером аргумента у литерала.**
    Вхождение может лежать под строителем (`copy2(os.path.join(root, rel), dst)`)
    либо под именем (`copy2(OFFICE, dst)`), и в обоих случаях слот тот же.
    """
    dotted = _dotted(call.func)
    tail = dotted.rsplit(".", 1)[-1] if dotted else ""
    if tail not in FILE_DOOR_CALLS:
        return None, ""
    recv = call.func.value if isinstance(call.func, ast.Attribute) else None
    in_recv = recv is not None and _role_contains(recv, node)
    slot: Optional[int] = None
    for index, arg in enumerate(call.args):
        if _role_contains(arg, node):
            slot = index
            break
    kw: Optional[str] = None
    if slot is None and not in_recv:
        for keyword in call.keywords:
            if keyword.arg and _role_contains(keyword.value, node):
                kw = keyword.arg
                break
    if tail in FILE_DOOR_COPY:
        if slot == 0 or kw == "src":
            return DIR_SOURCE, f"{FILE_SOURCE_WHY}: {dotted}"
        if (slot is not None and slot >= 1) or kw == "dst":
            # ⚠️ ПРИЁМНИК КОПИИ — ТРЕТИЙ ИСХОД, а не «место записи» (поймано
            # ЗАМЕРОМ на себе, #1483). Первая редакция отвечала здесь
            # `DIR_SINK`, и это была ВЫДУМАННАЯ находка: в
            # `shutil.copyfile(_TOOL, сцена/"named_data_dir_census.py")` литерал
            # лежит ТОЛЬКО в приёмнике, а источником идёт ИМЯ `_TOOL` —
            # настоящий прибор. Сказать про такой зов «байтов прибора тут нет»
            # значило бы СНЯТЬ привязку живой батареи: `batteries_of` снимает
            # её по MENTION, и две пары «прибор × батарея» из населения
            # ИСЧЕЗЛИ. У записи (`write_text`, `open(…,"w")`) источника нет
            # вовсе — там `DIR_SINK` верен; у копии он ЕСТЬ, и вхождение в
            # приёмник о нём не говорит НИЧЕГО.
            return DIR_UNNAMED, f"{FILE_DOOR_COPY_SINK}: {dotted}"
        return DIR_UNNAMED, f"{FILE_DOOR_SLOT_UNREAD}: {dotted}"
    if tail in FILE_DOOR_SINK:
        if in_recv:
            return DIR_SINK, f"{FILE_SINK_WHY}: {dotted}"
        # Путь лежит в СОДЕРЖИМОМ записи, а не приёмником: направления у такого
        # вхождения нет, и выдать его за приёмник значило бы назвать местом
        # записи текст, который лишь НАЗЫВАЕТ путь.
        return DIR_UNNAMED, f"{FILE_DOOR_SLOT_UNREAD}: {dotted}"
    if tail in FILE_DOOR_ERASE:
        return DIR_UNNAMED, f"{FILE_DOOR_ERASED}: {dotted}"
    # `open`: направление решает РЕЖИМ, и у двух форм зова он лежит в РАЗНЫХ
    # местах — `open(<путь>, "w")` против `(<путь>).open("w")`. Спрашивать
    # номер слота вслепую значило бы прочитать путь как режим.
    mode: Optional[ast.AST] = None
    args = list(call.args)
    head = 0 if in_recv else 1
    if len(args) > head:
        mode = args[head]
    else:
        for keyword in call.keywords:
            if keyword.arg == "mode":
                mode = keyword.value
                break
    if mode is None:
        return None, ""                      # режим не назван ⇒ ЧТЕНИЕ
    if isinstance(mode, ast.Constant) and isinstance(mode.value, str):
        if any(ch in mode.value for ch in "wax+"):
            return DIR_SINK, f"{FILE_SINK_WHY}: {dotted}"
        return None, ""                      # чтение — прежний разбор как шёл
    return DIR_UNNAMED, f"{FILE_DOOR_MODE_UNREAD}: {dotted}"


def _role_parents(tree: ast.AST) -> dict:
    """Родитель каждого узла. Цепь родителей — единственный способ спросить
    ПОЗИЦИЮ литерала: сам по себе литерал о своей роли не говорит ничего."""
    out: dict = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            out[child] = node
    return out


#: Узлы, ПРИВЯЗЫВАЮЩИЕ значение имени. Перечень ЗАКРЫТ и читается ДВУМЯ
#: читателями — `_role_bound_names` (какие имена) и `path_literal_role` (есть ли
#: тут привязка вообще). Своя копия у второго означала бы форму, которую первый
#: знает, а второй не спрашивает: #1480 поймал ровно это на себе — формы
#: итерации были добавлены в перечень имён и НЕ добавлены в ветку подъёма,
#: отчего цепь через `for` молча падала в «вхождение внутри FunctionDef».
_ROLE_BINDINGS = (ast.Assign, ast.AnnAssign, ast.NamedExpr, ast.withitem,
                  ast.For, ast.AsyncFor, ast.comprehension)


def _role_bound_names(node: ast.AST) -> list[str]:
    """Имена, которым узел ПРИВЯЗЫВАЕТ значение. Перечень форм ЗАКРЫТ и назван.

    Шесть форм, и каждая встречена замером: `x = …` (`ast.Assign`), `x: T = …`
    (`ast.AnnAssign`), `(x := …)` (`ast.NamedExpr`), `with … as x`
    (`ast.withitem`) — четвёртая до ADR-1298 не читалась вовсе и несёт самый
    частый трал батареи `with open(<путь>) as fh`, — и ДВЕ формы ИТЕРАЦИИ
    (ADR-1299): `for x in …` (`ast.For`/`ast.AsyncFor`) и `… for x in …`
    (`ast.comprehension`).

    **ИТЕРАЦИЯ РАЗВОРАЧИВАЕТ КОНТЕЙНЕР, а присваивание — нет**, и в этом вся
    разница с правилом «КОНТЕЙНЕР ПРИВЯЗКОЙ НЕ ЯВЛЯЕТСЯ»: `rows = [<путь>]`
    привязывает имя к СПИСКУ, а `for rel in (<путь>, …)` отдаёт имени САМ ПУТЬ.
    Считать их одним значило бы либо оправдать носителя ADR-1294, либо
    потерять самую частую цепь разбора текста прибора —
    `tree = ast.parse(<байты>)` → `for node in ast.walk(tree)` → утверждение.
    """
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        targets = list(getattr(node, "targets", ()) or ())
        tgt = getattr(node, "target", None)
        if tgt is not None:
            targets.append(tgt)
    elif isinstance(node, ast.NamedExpr):
        targets = [node.target]
    elif isinstance(node, ast.withitem):
        targets = [node.optional_vars] if node.optional_vars is not None else []
    elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
        tgt = node.target
        targets = list(tgt.elts) if isinstance(tgt, (ast.Tuple, ast.List)) else [tgt]
    else:
        return []
    return [t.id for t in targets if isinstance(t, ast.Name)]


def _role_scope(par: dict, node: ast.AST, limit: ast.AST) -> ast.AST:
    """ОБЛАСТЬ, в которой разрешается имя: ближайшая функция либо модуль.

    Область — не предел дешевизны, а ПРЕДМЕТ: имя, привязанное в одной функции,
    в другой функции есть ДРУГОЕ имя, и спрашивать о нём во всём модуле значит
    отвечать о чужой переменной (ADR-1299). Класс — не `ast.ClassDef`: тело
    класса делит имена с методами не так, как функция, и объявлять его областью
    пришлось бы с замером, которого нет; модуль как внешняя граница верен и для
    него.

    **Возвращается УЖЕ́ из двух: области и НАЗВАННОГО ГОРИЗОНТА (ADR-1297).**
    Первая редакция #1480 считала область из `par` безусловно — и ТИХО ЧИНИЛА
    порванный горизонт: контроль ADR-1297 «горизонт принят и ПРОИГНОРИРОВАН»
    (`horizon = call`) ПЕРЕСТАЛ краснеть, потому что область находила функцию
    в обход горизонта. Сужение, снимающее чужой положительный контроль, есть
    ослабление под видом починки (инв. #16).

    Вторая редакция останавливала ПОДЪЁМ на горизонте — и была бесполезна:
    горизонт-зов лежит НИЖЕ привязки, то есть подъём его не встречает ни разу.
    Поэтому узость меряется НАПРАВЛЕНИЕМ ВНИЗ: горизонт внутри области ⇒
    горизонт у́же, и ответ о имени даётся по нему.
    """
    cur = node
    for _ in range(_ROLE_MAX_HOPS):
        up = par.get(cur)
        if up is None:
            break
        if isinstance(up, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Module)):
            cur = up
            break
        cur = up
    if cur is limit:
        return limit
    probe: ast.AST = limit
    for _ in range(_ROLE_MAX_HOPS):
        nxt = par.get(probe)
        if nxt is None:
            return cur
        if nxt is cur:
            # Горизонт ВНУТРИ области ⇒ он у́же, и имя разрешается по нему.
            return limit
        probe = nxt
    return cur


def _role_holder_chain(par: dict, node: ast.AST) -> list[ast.AST]:
    """Цепь ОБЛАСТЕЙ, в которых разрешается короткое имя, от ближней к дальней.

    Правило языка, а не удобство: `_load(<путь>)` внутри теста зовёт либо
    вложенную функцию объемлющего кадра, либо функцию модуля, и спрашивать о
    ней во ВСЁМ дереве значило бы вернуть ровно предмет ADR-1299 — трал ШИРЕ
    своего предмета, только для адресата вместо имени.
    """
    scopes = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef)
    out: list[ast.AST] = []
    cur: ast.AST = node
    for _ in range(_ROLE_MAX_HOPS * 2):
        up = par.get(cur)
        if up is None:
            # КОРЕНЬ горизонта — тоже область, и у корня родителя нет по
            # построению. ⚠️ ПРЕЖНЯЯ РЕДАКЦИЯ ЭТОГО КОММЕНТАРИЯ говорила
            # «пропустить его значило бы не найти функцию модуля ни разу», и
            # ЗАМЕР #1482 её ОПРОВЕРГ: на живой поверхности ветвь срабатывает
            # 235 раз, и ВСЕ 235 — `ast.Module`, УЖЕ лежащий в `out` (он попал
            # туда шагом раньше, как `up` своего ребёнка), то есть НИ ОДНОГО
            # нового имени она не добавляет. Мутация, снявшая эту ветвь,
            # ЭКВИВАЛЕНТНА — и это ИЗМЕРЕНО, а не предположено: зовов у двери
            # ДВА (`cls` — `ast.ClassDef`, не область; `call` — `ast.Call`,
            # корнем не бывает), поэтому `cur` доходит до корня только ПОСЛЕ
            # того, как корень был виден как `up`. Ветвь ОСТАВЛЕНА защитой от
            # ТРЕТЬЕГО зова, который подал бы саму область корнем; снять её
            # значило бы положиться на перечень зовов, которого никто не
            # гейтит. Комментарий, объявлявший мёртвую ветвь несущей, — тот же
            # дефект, что число приёмки в прозе: он не краснеет НИКОГДА.
            if isinstance(cur, scopes):
                out.append(cur)
            break
        if isinstance(up, scopes):
            out.append(up)
        cur = up
    return out


def _role_enclosing_class(par: dict, node: ast.AST) -> Optional[ast.ClassDef]:
    """Класс, ОБЪЕМЛЮЩИЙ сам зов. Не «класс с таким методом где-нибудь в файле».

    Различие ИЗМЕРЕНО на себе (цикл #1481): первая редакция ЗАМЕРА населения
    этой формы признавала методом батареи любой хвост, совпавший с именем метода
    ЛЮБОГО класса файла, и зачла `self.scene.path` методом — приёмник там
    `self.scene`, а не `self`. Населения вышло 17 вместо 14, то есть дословно
    урок ADR-1074: число, снятое СОВПАДЕНИЕМ ПО ИМЕНИ, отвечает на другой вопрос.
    """
    cur: ast.AST = node
    for _ in range(_ROLE_MAX_HOPS * 2):
        up = par.get(cur)
        if up is None:
            return None
        if isinstance(up, ast.ClassDef):
            return up
        cur = up
    return None


def _role_class_chain(par: dict, cls: ast.ClassDef) -> list[ast.AST]:
    """Класс и его БАЗЫ, объявленные в том же дереве (миксины сцен).

    Базу ищем в дереве разбора: класс из чужого модуля сюда не попадает, и это
    третий исход, а не «метода нет» — тело чужого класса отсюда не видно ПО
    ПОСТРОЕНИЮ.
    """
    root = _role_holder_chain(par, cls)
    top = root[-1] if root else cls
    by_name = {node.name: node for node in ast.walk(top)
               if isinstance(node, ast.ClassDef)}
    out: list[ast.AST] = []
    queue = [cls]
    seen: set[int] = set()
    for _ in range(_ROLE_MAX_HOPS):
        if not queue:
            break
        cur = queue.pop(0)
        if id(cur) in seen:
            continue
        seen.add(id(cur))
        out.append(cur)
        for base in cur.bases:
            if isinstance(base, ast.Name) and base.id in by_name:
                queue.append(by_name[base.id])
    return out


def _role_callee_def(par: dict, call: ast.Call
                     ) -> Optional[ast.FunctionDef | ast.AsyncFunctionDef]:
    """ОПРЕДЕЛЕНИЕ адресата зова в дереве разбора — либо `None` (не измерено).

    Две формы, и обе названы: короткое имя (`_load(…)`) разрешается по цепи
    кадров, `self.<имя>(…)` — в классе, ОБЪЕМЛЮЩЕМ зов, и в его базах того же
    дерева. Цепь атрибутов длиннее одного сегмента (`self.scene.path(…)`,
    `kmlc._declaration_of(…)`) адресатом в дереве НЕ является: приёмник там
    чужой объект либо чужой модуль, и его параметры отсюда не видны.
    """
    func = call.func
    if isinstance(func, ast.Name):
        wanted = func.id
        holders = _role_holder_chain(par, call)
    elif (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name)
            and func.value.id == "self"):
        wanted = func.attr
        cls = _role_enclosing_class(par, call)
        if cls is None:
            return None
        holders = _role_class_chain(par, cls)
    else:
        return None
    for holder in holders:
        for child in ast.iter_child_nodes(holder):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                    and child.name == wanted:
                return child
    return None


def _role_binds_receiver(fn: ast.AST, call: ast.Call) -> bool:
    """Съедает ли зов ПЕРВЫЙ параметр адресата приёмником (`self`/`cls`).

    Декораторы СПРАШИВАЮТСЯ, а не предполагаются: `@staticmethod` первого
    параметра не съедает, и смещение на единицу отправило бы путь в СОСЕДНИЙ
    параметр — ответ о слоте, которого зов не называл. Замер #1481: из восьми
    позиций формы `self.<имя>` шесть зовут именно `@staticmethod`.
    """
    if not (isinstance(call.func, ast.Attribute)
            and isinstance(call.func.value, ast.Name)
            and call.func.value.id == "self"):
        return False
    for dec in getattr(fn, "decorator_list", ()) or ():
        name = dec.id if isinstance(dec, ast.Name) else (
            dec.attr if isinstance(dec, ast.Attribute) else "")
        if name == "staticmethod":
            return False
    return True


def _role_contains(node: ast.AST, needle: ast.AST) -> bool:
    """Лежит ли `needle` в поддереве `node`. Тождество, а не равенство."""
    return any(sub is needle for sub in ast.walk(node))


def _role_param_slot(fn: "ast.FunctionDef | ast.AsyncFunctionDef",
                     call: ast.Call, node: ast.AST) -> Optional[str]:
    """ИМЯ параметра, в который ложится аргумент, СОДЕРЖАЩИЙ узел.

    `None` — слот НЕ НАЗВАН (третий исход): `**kwargs`, звёздочка перед нашей
    позицией, индекс за пределами перечня, keyword, которого у адресата нет.
    Каждый из них есть «не измерено», а не «параметр такой-то».
    """
    args = list(call.args)
    idx: Optional[int] = None
    for i, arg in enumerate(args):
        if _role_contains(arg, node):
            idx = i
            break
    kwname: Optional[str] = None
    if idx is None:
        for kw in call.keywords:
            if _role_contains(kw.value, node):
                if kw.arg is None:
                    return None
                kwname = kw.arg
                break
        if kwname is None:
            return None
    slots = list(getattr(fn.args, "posonlyargs", ()) or ()) + list(fn.args.args)
    if kwname is not None:
        named = {a.arg for a in slots} | {a.arg for a in fn.args.kwonlyargs}
        return kwname if kwname in named else None
    assert idx is not None
    if any(isinstance(a, ast.Starred) for a in args[:idx]):
        return None
    pos = idx + (1 if _role_binds_receiver(fn, call) else 0)
    return slots[pos].arg if pos < len(slots) else None


def _role_param_hop(par: dict, call: ast.Call, node: ast.AST, *,
                    through_content: bool,
                    hops: int) -> tuple[Optional[str], str]:
    """ПОТОК ПАРАМЕТРА: куда приходит путь, уехавший аргументом ЧУЖОГО зова.

    ADR-1300. Остаток верха вилки ADR-1299 назвал эту форму первым кандидатом и
    сказал прямо: «настоящий ВТОРОЙ ХОП закроет только мера потока ПАРАМЕТРА,
    её НЕТ». Замер #1481 на живом дереве: из 26 позиций рода «аргумент чужого
    зова» у **14** адресат ОПРЕДЕЛЁН в дереве батареи (8 методов объемлющего
    класса + 6 функций модуля), у 12 — нет (цепь атрибутов 9, короткое имя вне
    модуля 3), и это ВЕРХНЯЯ граница того, что мера способна разрешить.

    **Дверь ОДНА на оба сайта** (`path_literal_role` — путь АРГУМЕНТ зова;
    `_role_of_name` — ИМЯ, которому путь привязан, уехало аргументом). Своя
    копия у второго означала бы ровно «половину починки, оставившую второй
    сайт» — класс, пойманный циклом #1217 и записанный в правило.

    **Без НАЗВАННОГО горизонта хоп ИНЕРТЕН ПО ПОСТРОЕНИЮ, и это свойство, а не
    совпадение:** `par` есть карта горизонта, а при горизонте-зове (ADR-1297)
    в ней нет ни одного `FunctionDef` выше зова, поэтому адресат не находится и
    ответ остаётся `PARAM_HOP_NO_DEF`. Молчаливое расширение карты до дерева
    вернуло бы предмет ADR-1297: поведение названного горизонта под вывеской
    неназванного.

    Исходы различимы (инв. #17): `ROLE_TOOL` · `ROLE_MENTION` · `None` с
    НАЗВАННОЙ причиной — адресата нет · слот не назван · хопы исчерпаны ·
    параметр никуда не пришёл.
    """
    if hops <= 0:
        return None, PARAM_HOP_EXHAUSTED
    fn = _role_callee_def(par, call)
    if fn is None:
        return None, PARAM_HOP_NO_DEF
    param = _role_param_slot(fn, call, node)
    if param is None:
        return None, PARAM_HOP_NO_SLOT
    verdict, why = _role_of_name(fn, par, param,
                                 through_content=through_content,
                                 _param_hops=hops - 1)
    if verdict == ROLE_TOOL:
        return ROLE_TOOL, (f"параметр {param} помощника {fn.name} доходит "
                           "до бегуна/загрузчика")
    if verdict == ROLE_MENTION:
        return ROLE_MENTION, (
            f"{CONTENT_IN_CLAIM}: параметр {param} помощника {fn.name}"
            if through_content else
            f"параметр {param} помощника {fn.name} идёт только в утверждение")
    return None, why or PARAM_HOP_NOWHERE


def _role_of_name(tree: ast.AST, par: dict, name: str,
                  _seen: frozenset = frozenset(), *,
                  through_content: bool = False,
                  _param_hops: int = _ROLE_MAX_PARAM_HOPS
                  ) -> tuple[Optional[str], str]:
    """Куда приходит ИМЯ, которому путь привязан. `None` — не разобрано.

    **`tree` здесь есть ОБЛАСТЬ, а не модуль (ADR-1299).** До #1480 трал искал
    загрузки имени во ВСЁМ модуле, и это была зеркальная половина ADR-1298: там
    трал был КОРОЧЕ предмета, здесь — ШИРЕ. Замер на вершине `92624ad9b`:
    `office` привязан в ТРЁХ разных функциях `test_helper_execution_census.py`
    (724 · 757 · 1177), в утверждение идёт РОВНО ОДИН (757), а дверь отвечала
    «имя office идёт только в утверждение» про все три — вердикт, верный для
    одного и ВЫДУМАННЫЙ для двух. Цена: `batteries_of` снимал привязку по
    MENTION, поэтому **7 пар «прибор × батарея» отрицались вердиктом, которого
    никто не мерил**, а с ними из населения уходили 7 зовов.

    **ЦЕПЬ ИМЁН, а не одно имя (ADR-1298).** До #1479 трал шёл по загрузкам
    ОДНОГО имени и молча обрывался на ВТОРОЙ привязке: `path = join(…)` → `with
    open(path) as fh` → `src = fh.read()` → `assertIn(…, src)` — три звена, и
    ответ выносился после первого. Теперь наследник спрашивается тем же зовом,
    глубина ограничена `_ROLE_MAX_NAME_HOPS`, а её исчерпание есть ТРЕТИЙ исход
    с причиной (`NAME_CHAIN_EXHAUSTED`), а не «данное».

    **Замыкание цепи безвредно и молчаливо:** `x = f(x)` вернёт `None` в своём
    кадре, ответ приходит из внешнего — поэтому своей причины у него нет.

    ХОП ЧЕРЕЗ ОБЩЕГО ПОМОЩНИКА (имя уехало аргументом ЧУЖОЙ функции) судится с
    ADR-1300 — ОДИН хоп, дверью `_role_param_hop`, и это ВТОРОЙ её сайт. Своей
    копии разбора здесь нет: разойдись она с первым сайтом, один вопрос получил
    бы два ответа. Помощник ВНЕ дерева разбора остаётся третьим исходом
    (`PARAM_HOP_NO_DEF`): его параметров отсюда не видно ПО ПОСТРОЕНИЮ.

    `through_content` наследуется от привязки: байты, пришедшие к бегуну, —
    это НЕ запуск пути (`CONTENT_AT_RUNNER`), и трал обязан нести этот признак
    через всю цепь, иначе второе звено объявит инструментом то, что первое
    инструментом не считало.
    """
    if name in _seen:
        # ЕДИНСТВЕННАЯ защита от замыкания цепи. Второй отсев (`b not in seen`
        # при сборе наследников) делал эту ветку НЕДОСТИЖИМОЙ, то есть мёртвой:
        # мутация, снявшая её, ВЫЖИЛА в первом прогоне #1479 при всех зелёных.
        return None, ""
    seen = _seen | {name}
    saw_claim = False
    cut_by_limit = False
    param_cut = False
    content_at_runner = False
    #: Причина третьего исхода ФАЙЛОВОЙ ДВЕРИ (ADR-1302). Отдельная ячейка, а не
    #: общее «цепь никуда не пришла»: починка у неё СВОЯ — назвать направление,
    #: а не поднимать предел цепи.
    file_door_unread: str = ""
    heirs: list[tuple[str, bool]] = []
    #: ОБЛАСТЬ каждого наследника — та, где он ПРИВЯЗАН, а не та, где спрошен
    #: предок: `src = fh.read()` внутри помощника и `src` в чужом тесте суть
    #: разные имена (ADR-1299).
    scopes: dict[str, ast.AST] = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Name) and node.id == name
                and isinstance(node.ctx, ast.Load)):
            continue
        cur: ast.AST = node
        content = through_content
        for _ in range(_ROLE_MAX_HOPS):
            up = par.get(cur)
            if up is None:
                break
            if isinstance(up, ast.Call):
                kind = _role_call_kind(up)
                # ВТОРОЙ САЙТ файловой двери (ADR-1302) — та же дверь, что у
                # литерала: разойдись копии, имя `OFFICE = join(…)` в
                # `shutil.copy2(OFFICE, сцена)` получило бы ответ, которого
                # литерал в том же слоте не получает.
                fdir, fwhy = file_door_direction(up, node)
                if fdir is not None:
                    if content:
                        file_door_unread = f"{CONTENT_AT_FILE_DOOR}: {_dotted(up.func) or '?'}"
                        break
                    if fdir == DIR_SOURCE:
                        return ROLE_TOOL, ""
                    # ⚠️ `DIR_SINK` У ИМЕНИ — ТРЕТИЙ ИСХОД, а не упоминание
                    # (поймано ЗАМЕРОМ на себе, #1483). Первая редакция ставила
                    # здесь `saw_claim`, и это СНИМАЛО привязку ПЯТНАДЦАТИ
                    # живых пар: у имени вхождений МНОГО, и одно из них —
                    # запись сцены — о прочих не говорит ничего.
                    # `test_office_hollow_counter_probe` пишет заглушку по
                    # `OFFICE_REL` (строка 46) И читает НАСТОЯЩИЕ байты шага
                    # 0-офис по нему же (строка 55); первое вхождение объявляло
                    # батарею упоминанием, второе никакого флага не ставит
                    # вовсе — оси «все ли вхождения учтены» у этого читателя
                    # НЕТ, поэтому MENTION здесь был бы выдумкой. У ЛИТЕРАЛА
                    # вопрос другой: там вхождение ОДНО, и `DIR_SINK` верен.
                    file_door_unread = (f"{FILE_DOOR_SINK_AT_NAME}: "
                                        f"{_dotted(up.func) or '?'}") \
                        if fdir == DIR_SINK else fwhy
                    break
                if kind == "runner":
                    if content:
                        # Байты у бегуна — НАЗВАННОЕ состояние, а не «цепь
                        # никуда не пришла»: склей их, и починка «а куда же
                        # всё-таки пришло» искалась бы не там.
                        content_at_runner = True
                        break
                    return ROLE_TOOL, ""
                if kind == "assert":
                    saw_claim = True
                    break
                if kind in ("builder", "content", "traverse"):
                    # ПЕРЕЧИСЛИТЕЛЬ род НЕ объявляет — он его НАСЛЕДУЕТ, и
                    # поэтому стои́т в том же `or`, а не ставит признак сам.
                    content = content or kind == "content"
                    cur = up
                    continue
                # ВТОРОЙ САЙТ потока параметра (ADR-1300): имя уехало аргументом
                # ЧУЖОГО зова. Дверь ТА ЖЕ, что у первого сайта: своя копия
                # означала бы «половину починки, оставившую второй сайт».
                hop_role, hop_why = _role_param_hop(
                    par, up, node, through_content=content, hops=_param_hops)
                if hop_role == ROLE_TOOL:
                    return ROLE_TOOL, ""
                if hop_role == ROLE_MENTION:
                    saw_claim = True
                elif hop_why == PARAM_HOP_EXHAUSTED:
                    # ПРЕДЕЛ ХОПОВ ПАРАМЕТРА и предел ЦЕПИ ИМЁН — РАЗНЫЕ пределы,
                    # и склеить их значило бы послать починку не туда: поднимать
                    # пришлось бы не тот предел, который на самом деле сработал.
                    param_cut = True
                elif hop_why == NAME_CHAIN_EXHAUSTED:
                    cut_by_limit = True
                elif hop_why == CONTENT_AT_RUNNER:
                    content_at_runner = True
                break
            if isinstance(up, (ast.Assert, ast.Compare)):
                saw_claim = True
                break
            bound = _role_bound_names(up)
            if bound:
                heirs.extend((b, content) for b in bound)
                for b in bound:
                    scopes[b] = _role_scope(par, up, tree)
                break
            cur = up
    for heir, content in heirs:
        if len(seen) >= _ROLE_MAX_NAME_HOPS:
            cut_by_limit = True
            continue
        # Бюджет хопов ПАРАМЕТРА наследуется, а не обновляется: обнови его — и
        # цепь `помощник → наследник → помощник` уходила бы вглубь без предела,
        # а «исчерпано» никогда не печаталось бы (ADR-1300).
        verdict, why = _role_of_name(scopes.get(heir, tree), par, heir, seen,
                                     through_content=content,
                                     _param_hops=_param_hops)
        if verdict == ROLE_TOOL:
            return ROLE_TOOL, ""
        if verdict == ROLE_MENTION:
            saw_claim = True
        elif why == NAME_CHAIN_EXHAUSTED:
            cut_by_limit = True
        elif why == PARAM_HOP_EXHAUSTED:
            param_cut = True
        elif why == CONTENT_AT_RUNNER:
            content_at_runner = True
        elif why.startswith(FILE_DOOR_UNREAD_WHYS):
            file_door_unread = why
    if saw_claim:
        return ROLE_MENTION, ""
    if cut_by_limit:
        return None, NAME_CHAIN_EXHAUSTED
    if param_cut:
        return None, PARAM_HOP_EXHAUSTED
    if file_door_unread:
        return None, file_door_unread
    return None, CONTENT_AT_RUNNER if content_at_runner else ""


def path_literal_role(tree: ast.AST, par: dict,
                      literal: ast.Constant) -> tuple[str, str]:
    """РОЛЬ одного вхождения литерала-пути: инструмент · данное · НЕ РАЗОБРАНО.

    Дверь ОДНА на всех читателей роли: разойдись копии — привязку решали бы ДВА
    разных ответа на один вопрос, и батарея проходила бы через ту из них, чьё
    имя короче набрать (урок цикла #274).

    **КОНТЕЙНЕР ПРИВЯЗКОЙ НЕ ЯВЛЯЕТСЯ** — то же правило, что у сторожа
    претензии `injected-clock`: `rep["rows"] = [{"rel": <путь>}]` привязывает
    имя к СПИСКУ, а не к пути, и считать такое вхождение инструментом значило
    бы оправдать ровно носителя ADR-1294. Зато `subprocess.run([sys.executable,
    <путь>])` контейнер ТОЖЕ пересекает — и остаётся инструментом, потому что
    над контейнером стои́т бегун. Решает не контейнер, а то, КУДА цепь пришла.
    """
    crossed = False
    through_content = False
    cur: ast.AST = literal
    for _ in range(_ROLE_MAX_HOPS):
        up = par.get(cur)
        if up is None:
            # ГОРИЗОНТ исчерпан — это ответ о том, что дали ЧИТАТЕЛЮ, а не о
            # коде. Оба исхода третьи (инв. #17): под `crossed` до #1478 стоял
            # `ROLE_MENTION`, то есть fail-OPEN — контейнер пересекает и
            # `subprocess.run([sys.executable, <путь>])`, а бегун над ним
            # стои́т ВЫШЕ горизонта.
            return (ROLE_UNREAD, HORIZON_EXHAUSTED_IN_CONTAINER) if crossed \
                else (ROLE_UNREAD, HORIZON_EXHAUSTED)
        if isinstance(up, ast.Call):
            kind = _role_call_kind(up)
            dotted = _dotted(up.func) or "?"
            # ФАЙЛОВАЯ ДВЕРЬ спрашивается ПЕРВОЙ (ADR-1302): её тайлы не
            # пересекаются ни с бегунами, ни с утверждениями (храповик
            # `test_call_role_file_door_direction`), а `open` на ЧТЕНИЕ она
            # возвращает прежнему разбору сама.
            fdir, fwhy = file_door_direction(up, literal)
            if fdir is not None:
                if through_content:
                    return ROLE_UNREAD, f"{CONTENT_AT_FILE_DOOR}: {dotted}"
                if fdir == DIR_SOURCE:
                    return ROLE_TOOL, fwhy
                if fdir == DIR_SINK:
                    return ROLE_MENTION, fwhy
                return ROLE_UNREAD, fwhy
            if kind == "runner":
                # Байты у бегуна — ДРУГОЕ утверждение, и третье (ADR-1298):
                # `exec`/`compile` содержимое исполняют, но путь при этом
                # инструментом не становится, а «не измерено» выдавать за
                # «инструмент» значит растить привязку, которой нет.
                if through_content:
                    return ROLE_UNREAD, f"{CONTENT_AT_RUNNER}: {dotted}"
                return ROLE_TOOL, f"аргумент бегуна/загрузчика {dotted}"
            if kind == "assert":
                return ROLE_MENTION, (f"{CONTENT_IN_CLAIM}: {dotted}"
                                      if through_content
                                      else f"аргумент утверждения {dotted}")
            if kind in ("builder", "content", "traverse"):
                through_content = through_content or kind == "content"
                cur = up
                continue
            if crossed:
                return ROLE_MENTION, f"элемент коллекции в аргументе {dotted}"
            # ПЕРВЫЙ САЙТ потока параметра (ADR-1300): путь лежит АРГУМЕНТОМ
            # чужого зова. Текст причины третьего исхода СОХРАНЁН ПРЕФИКСОМ —
            # по нему считают род отчёты приборов класса, и подменить его
            # значило бы обнулить ряд, который сам же и мерил предмет.
            # Узлом слота идёт САМ ЛИТЕРАЛ, а не `cur`: вхождение в
            # keyword-аргумент поднимает цепь через узел `ast.keyword`, и
            # поиск «какой аргумент СОДЕРЖИТ узел» по нему не нашёл бы ничего —
            # молчаливое «слот не назван» там, где слот назван.
            hop_role, hop_why = _role_param_hop(
                par, up, literal, through_content=through_content,
                hops=_ROLE_MAX_PARAM_HOPS)
            if hop_role is not None:
                return hop_role, hop_why
            return ROLE_UNREAD, f"аргумент чужого зова {dotted} — {hop_why}"
        if isinstance(up, _ROLE_CONTAINERS):
            crossed = True
            cur = up
            continue
        if isinstance(up, ast.Subscript) and cur is getattr(up, "slice", None):
            return ROLE_MENTION, "ключ подстрочного обращения"
        if isinstance(up, (ast.Assert, ast.Compare)):
            return ROLE_MENTION, "член утверждения"
        if isinstance(up, _ROLE_BINDINGS):
            if crossed:
                return ROLE_MENTION, "имя держит КОНТЕЙНЕР, а не путь"
            unread_why = NAME_CHAIN_NOWHERE
            scope = _role_scope(par, up, tree)
            for tgt_id in _role_bound_names(up):
                verdict, why = _role_of_name(scope, par, tgt_id,
                                             through_content=through_content)
                if verdict == ROLE_TOOL:
                    return ROLE_TOOL, f"имя {tgt_id} доходит до бегуна/загрузчика"
                if verdict == ROLE_MENTION:
                    return ROLE_MENTION, (
                        f"{CONTENT_IN_CLAIM}: имя {tgt_id}" if through_content
                        else f"имя {tgt_id} идёт только в утверждение")
                if why in (NAME_CHAIN_EXHAUSTED, CONTENT_AT_RUNNER) \
                        or why.startswith(FILE_DOOR_UNREAD_WHYS):
                    unread_why = why
            return ROLE_UNREAD, unread_why
        if isinstance(up, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                           ast.Module, ast.Return)):
            return ((ROLE_MENTION, "лежит в контейнере внутри тела") if crossed
                    else (ROLE_UNREAD, f"вхождение внутри {type(up).__name__}"))
        cur = up
    return ROLE_UNREAD, "цепь родителей длиннее предела"


def battery_path_role(tree: ast.AST,
                      paths: Iterable[str]) -> tuple[str, list[tuple]]:
    """Вердикт БАТАРЕИ о пути прибора и перечень вхождений с ролями.

    Инструмент, если ХОТЬ ОДНО вхождение — инструмент: батарея, которая прибор
    и зовёт, и упоминает, прибор всё-таки зовёт. Упоминание — только когда
    инструментом не является НИ ОДНО вхождение и ни одно не осталось
    неразобранным: иначе это третий исход, и он привязку не снимает.
    """
    wanted = frozenset(paths)
    par = _role_parents(tree)
    rows: list[tuple] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and node.value in wanted:
            role, why = path_literal_role(tree, par, node)
            rows.append((getattr(node, "lineno", -1), node.value, role, why))
    if not rows:
        return ROLE_UNREAD, rows
    roles = {role for _ln, _val, role, _why in rows}
    if ROLE_TOOL in roles:
        return ROLE_TOOL, rows
    if roles == {ROLE_MENTION}:
        return ROLE_MENTION, rows
    return ROLE_UNREAD, rows


def batteries_of(repo_root: pathlib.Path, subjects: Iterable[str],
                 battery_rels: Optional[Iterable[str]] = None,
                 *, roles: Optional[dict] = None,
                 dyn_unmeasured: Optional[list] = None
                 ) -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    """Для каждого прибора — его батареи и ДВЕРЬ каждой.

    Возвращает также перечень НЕ РАЗОБРАННЫХ батарей с причиной: батарея,
    которую не прочитали, не есть батарея, которой нет.

    Дверь `DOOR_PATH` выдаётся по РОЛИ вхождения, а не по совпадению строки
    (ADR-1295): путь-ДАННОЕ привязки не даёт, путь-ИНСТРУМЕНТ даёт, а
    неразобранная позиция даёт её ПО-ПРЕЖНЕМУ и держит верх вилки (инв. #17).

    `roles` — необязательный приёмник замера: словарь
    `(прибор, батарея) -> (роль, причина)`. Арность возврата НЕ тронута
    намеренно — её читают четыре сторонних читателя, и смена сигнатуры
    покрасила бы их по причине, не имеющей отношения к предмету.

    `dyn_unmeasured` — такой же приёмник ТРЕТЬЕГО исхода третьей двери ввоза
    (ADR-1303): батарея, ввозящая модуль по НЕ-ЛИТЕРАЛЬНОМУ точечному имени,
    не говорит, какой это модуль, и пропустить её молча значило бы выдать
    «не измерено» за «ввоза нет» (инв. #17).
    """
    subjects = list(subjects)
    rels = list(battery_rels) if battery_rels is not None else battery_files(repo_root)
    keymap: dict[str, set[str]] = {}
    for rel in subjects:
        for key in subject_keys(rel):
            keymap.setdefault(key, set()).add(rel)
    basenames = {rel: pathlib.PurePath(rel).name for rel in subjects}

    found: dict[str, dict[str, str]] = {rel: {} for rel in subjects}
    unparsed: dict[str, str] = {}
    for battery in rels:
        path = repo_root / battery
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            unparsed[battery] = f"{type(exc).__name__}: {exc}"
            continue
        literals = {node.value for node in ast.walk(tree)
                    if isinstance(node, ast.Constant) and isinstance(node.value, str)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for rel in keymap.get(alias.name, ()):
                        found[rel][battery] = DOOR_IMPORT
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                for rel in keymap.get(base, ()):
                    found[rel][battery] = DOOR_IMPORT
                for alias in node.names:
                    for rel in keymap.get(f"{base}.{alias.name}", ()):
                        found[rel][battery] = DOOR_IMPORT
        # ТРЕТЬЯ дверь ввоза (ADR-1303) — ТА ЖЕ, что у `battery_bindings`: своя
        # копия разбора здесь означала бы, что один вопрос получает ДВА ответа,
        # и привязку давал бы тот читатель, чьё имя короче набрать (урок #274).
        # Исполняют прибор ОБА исхода, `DYN_BINDS` и `DYN_EXECUTES`: привязка
        # батареи есть вопрос «прибор запущен», а не «под каким он именем».
        for site in dynamic_import_sites(tree):
            if site.outcome == DYN_UNMEASURED:
                if dyn_unmeasured is not None:
                    dyn_unmeasured.append((battery, site.lineno, site.why))
                continue
            if site.outcome == DYN_PROBE_ONLY:
                continue
            for rel in keymap.get(site.dotted or "", ()):
                found[rel][battery] = DOOR_IMPORT
        for rel in subjects:
            if battery in found[rel]:
                continue
            if not (rel in literals or basenames[rel] in literals):
                continue
            role, _rows = battery_path_role(tree, (rel, basenames[rel]))
            if roles is not None:
                roles[(rel, battery)] = (role, _role_reason(_rows, role))
            if role == ROLE_MENTION:
                # Путь лежит ДАННЫМ: батарея прибор НЕ достаёт. Привязать её
                # значило бы засчитать субъекту ЛЮБУЮ её пробу — ровно носитель
                # ADR-1294.
                continue
            found[rel][battery] = DOOR_PATH
    return found, unparsed


def _role_reason(rows: list[tuple], role: str) -> str:
    """Причина вердикта роли — ПЕРВОЕ вхождение, его обосновавшее.

    Причина печатается всегда: «привязки нет» без названной позиции
    неотличимо от «литерала не было вовсе».
    """
    for _ln, _val, got, why in rows:
        if got == role:
            return f"строка {_ln}: {why}"
    return "вхождений литерала не найдено"


# ───────────────────────────── перепись ──────────────────────────────────────


@dataclass(frozen=True)
class Row:
    rel: str
    outcome: str
    rod: Optional[str] = None
    probes: tuple[Probe, ...] = ()
    batteries: tuple[str, ...] = ()
    doors: tuple[str, ...] = ()
    reason: Optional[str] = None


@dataclass
class Census:
    population: int = 0
    counts: dict[str, int] = field(default_factory=dict)
    rods: dict[str, int] = field(default_factory=dict)
    rows: list[Row] = field(default_factory=list)
    unparsed_batteries: dict[str, str] = field(default_factory=dict)
    surface_source: str = ""
    item_forms: dict[str, int] = field(default_factory=dict)
    #: Роли вхождений литерала-пути по ПРИВЯЗКАМ (ADR-1295). Предмет —
    #: `ROLE_MENTION` (привязка снята), верх вилки — `ROLE_UNREAD` (привязка
    #: осталась, позиция не разобрана). Одно число вместо вилки выдало бы
    #: неизвестное за ноль.
    path_roles: dict[str, int] = field(default_factory=dict)
    #: Снятые привязки поимённо: «упоминание сняли» обязано быть отличимо от
    #: «упоминания не было» (инв. #17).
    mention_bindings: tuple[tuple[str, str, str], ...] = ()
    #: Привязки, уцелевшие ТОЛЬКО на неразобранной позиции — верх вилки.
    unread_bindings: tuple[tuple[str, str, str], ...] = ()


def measure(repo_root, subjects: Iterable[str],
            surface_source: str = "вход") -> Census:
    """Перепись класса по НАЗВАННОМУ перечню приборов.

    `subjects` — вход, а не умолчание: перечень приборов есть поверхность
    соседнего прибора, и выдумывать её здесь значило бы завести ВТОРОЕ
    объявление того же класса.
    """
    root = pathlib.Path(repo_root)
    subjects = sorted(set(subjects))
    if not subjects:
        raise Refused(
            "перечень приборов ПУСТ: о населении класса «прибор без пробы» нечем "
            "ответить, а ноль здесь был бы свойством входа, а не дерева")
    roles: dict = {}
    batteries, unparsed = batteries_of(root, subjects, roles=roles)
    census = Census(population=len(subjects), surface_source=surface_source,
                    unparsed_batteries=dict(unparsed))
    census.path_roles = {role: sum(1 for got, _why in roles.values() if got == role)
                         for role in PATH_ROLES}
    census.mention_bindings = tuple(
        (rel, battery, why) for (rel, battery), (got, why) in sorted(roles.items())
        if got == ROLE_MENTION)
    census.unread_bindings = tuple(
        (rel, battery, why) for (rel, battery), (got, why) in sorted(roles.items())
        if got == ROLE_UNREAD)
    for rel in subjects:
        own = batteries.get(rel, {})
        if not (root / rel).exists():
            census.rows.append(Row(rel=rel, outcome=UNMEASURED, rod=SUBJECT_UNPARSED,
                                   reason=f"прибора нет в дереве {root}"))
            continue
        if not own:
            if unparsed:
                # «батареи нет» утверждать нельзя, пока часть батарей не
                # прочитана: дверь импорта у неразобранного файла невидима.
                census.rows.append(Row(
                    rel=rel, outcome=UNMEASURED, rod=BATTERY_UNPARSED,
                    reason="батарея не найдена, но не разобрано "
                           f"{len(unparsed)} файл(ов) батарей: "
                           + "; ".join(f"{b}: {w}" for b, w in
                                       sorted(unparsed.items())[:3])))
                continue
            census.rows.append(Row(rel=rel, outcome=NO_PROBE, rod=BATTERY_ABSENT,
                                   reason="ни одна батарея не ввозит прибор и не "
                                          "называет его путь"))
            continue
        try:
            subject_source = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            census.rows.append(Row(rel=rel, outcome=UNMEASURED, rod=SUBJECT_UNPARSED,
                                   reason=f"{type(exc).__name__}: {exc}"))
            continue
        probes: list[Probe] = []
        bad: list[str] = []
        for battery, _door in sorted(own.items()):
            try:
                source = (root / battery).read_text(encoding="utf-8")
                probes += probes_in_battery(source, battery, rel, subject_source,
                                            root=root)
            except (OSError, SyntaxError, UnicodeDecodeError) as exc:
                bad.append(f"{battery}: {type(exc).__name__}: {exc}")
        if probes:
            census.rows.append(Row(rel=rel, outcome=HAS_PROBE,
                                   probes=tuple(probes),
                                   batteries=tuple(sorted(own)),
                                   doors=tuple(sorted(set(own.values())))))
        elif bad:
            census.rows.append(Row(rel=rel, outcome=UNMEASURED, rod=BATTERY_UNPARSED,
                                   batteries=tuple(sorted(own)),
                                   reason="; ".join(bad)))
        elif unparsed:
            census.rows.append(Row(
                rel=rel, outcome=UNMEASURED, rod=BATTERY_UNPARSED,
                batteries=tuple(sorted(own)),
                reason="пробы в прочитанных батареях нет, но не разобрано "
                       f"{len(unparsed)} файл(ов): "
                       + "; ".join(f"{b}: {w}" for b, w in
                                   sorted(unparsed.items())[:3])))
        else:
            census.rows.append(Row(rel=rel, outcome=NO_PROBE,
                                   rod=BATTERY_WITHOUT_PROBE,
                                   batteries=tuple(sorted(own)),
                                   doors=tuple(sorted(set(own.values()))),
                                   reason="батарея есть, живого зова с названным "
                                          "членом в ней нет"))
    census.counts = {outcome: sum(1 for r in census.rows if r.outcome == outcome)
                     for outcome in OUTCOMES}
    census.rods = {rod: sum(1 for r in census.rows if r.rod == rod)
                   for rod in NO_PROBE_RODS + UNMEASURED_RODS}
    census.item_forms = {form: sum(1 for r in census.rows for p in r.probes
                                   if p.item_form == form) for form in ITEM_FORMS}
    if sum(census.counts.values()) != census.population:
        raise Refused(
            f"сумма исходов {sum(census.counts.values())} не равна населению "
            f"{census.population} — перечень исходов не замкнут (инв. #17)")
    return census


# ───────────────────────────── поверхность (вход) ─────────────────────────────

#: Перепись поверхности класса «прибор, объявляющий вердикт о населении»
#: (ADR-935). Берётся у источника ЗОВОМ, а не копией перечня: копии нечем
#: состариться вместе с источником, и перепись хвалила бы охват, которого
#: больше нет.
SURFACE_TOOL = "spa_core/tests/_population_verdict_surface.py"


def surface_subjects(repo_root, timeout_s: float = 600.0) -> tuple[list[str], str]:
    """Приборы НАЗВАННОГО дерева: его собственная перепись поверхности.

    Зов подпроцессом, а не импорт: ввоз чужого модуля взял бы код из
    `sys.path`, то есть ответил бы о СВОЁМ дереве под видом ответа о названном
    (урок ADR-796). Тест-модули из поверхности ИСКЛЮЧЕНЫ и это сказано вслух:
    у теста батареи не бывает по устройству — он ею и является.
    """
    root = pathlib.Path(repo_root)
    tool = root / SURFACE_TOOL
    if not tool.exists():
        raise Refused(
            f"поверхность НЕ ПРОЧИТАНА: {SURFACE_TOOL} нет в дереве {root} — "
            "перечень приборов выдумывать здесь запрещено")
    try:
        proc = subprocess.run(
            [sys.executable, str(tool), "--repo-root", str(root), "--json"],
            capture_output=True, text=True, timeout=timeout_s,
            env={**os.environ})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Refused(f"поверхность НЕ ПРОЧИТАНА: {type(exc).__name__}: {exc}") from exc
    if proc.returncode not in (0, 1):
        raise Refused(
            f"поверхность НЕ ПРОЧИТАНА: {SURFACE_TOOL} вышел кодом "
            f"{proc.returncode}: {(proc.stderr or '').strip()[:300]}")
    try:
        doc = json.loads(proc.stdout)
    except (ValueError, TypeError) as exc:
        raise Refused(
            f"поверхность НЕ ПРОЧИТАНА: ответ {SURFACE_TOOL} не разобран "
            f"({type(exc).__name__})") from exc
    everyone = set(doc.get("candidates") or ()) | set(doc.get("declared") or ())
    if not everyone:
        raise Refused(
            "поверхность ПУСТА: перепись приборов не назвала ни одного — "
            "«приборов без пробы 0» было бы свойством входа, а не дерева")
    subjects = [rel for rel in sorted(everyone)
                if not pathlib.PurePath(rel).name.startswith("test_")]
    return subjects, SURFACE_TOOL


# ───────────────────────────── калибровка формы ──────────────────────────────

#: ИЗВЕСТНЫЕ члены по обе стороны. Каждый вычитан РУКАМИ, и адрес назван:
#: форма, потерявшая известного члена, мерой класса не является (G1029 п. 2).
#:
#: Сторона «проба ЕСТЬ» — три адреса, и третий намеренно ВНЕ поверхности:
#: `observation_channel_env_census` объявляет исходы туплами, поэтому
#: `_population_verdict_surface` его не находит, а детектор обязан находить.
KNOWN_WITH_PROBE: dict[str, str] = {
    "spa_core/tests/_tracker_content_door.py":
        "spa_core/tests/test_tracker_content_door_census.py::"
        "test_both_known_members_are_on_the_surface_with_their_door — "
        "`d.measure_surface(_REPO)` + assertIn по KNOWN_MEMBERS",
    "spa_core/monitoring/timeout_door_census.py":
        "spa_core/tests/test_timeout_door_census.py::"
        "test_the_instrument_does_not_become_its_own_finding — живое дерево "
        "`Path(tdc.__file__).resolve().parents[2]` + названный сосед "
        "`_artifact_stamp_clock_probe.py`",
    "spa_core/monitoring/census_consumer_census.py":
        "spa_core/tests/test_census_consumer_census.py::"
        "test_the_bridge_is_among_the_by_name_consumers — `live_measure()` "
        "по живому дереву + assertIn('spa_core/monitoring/findings_bridge.py')",
    "spa_core/tests/_telegram_doors.py":
        "spa_core/tests/test_telegram_doors_single_guard.py::"
        "test_every_known_door_is_still_visible — `doors.scan_repo()` БЕЗ "
        "аргументов (живой корень умолчанием прибора) + assertIn по KNOWN_DOORS",
    "spa_core/tests/_population_verdict_surface.py":
        "spa_core/tests/test_population_verdict_surface.py::"
        "test_every_declared_instrument_of_the_live_tree_is_in_form — "
        "`pvs.measure(живой корень)` + assertEqual([], census."
        "declared_outside_form): ось известных членов названа ПРИБОРОМ",
    "spa_core/monitoring/observation_channel_env_census.py":
        "spa_core/tests/test_observation_channel_env_census.py::"
        "test_the_surface_finds_every_known_member_of_the_class — "
        "`oc.census(_REPO_ROOT)` + assertIn по KNOWN (ADR-1040)",
}

#: Сторона «пробы НЕТ» — вычитана руками по той же мерке: в батарее ни одного
#: зова прибора о ЖИВОМ дереве, все сцены одноразовые.
KNOWN_WITHOUT_PROBE: dict[str, str] = {
    "scripts/forbidden_reach_census.py":
        "scripts/tests/test_forbidden_reach_census.py — все 14 зовов "
        "`census.measure(root)` идут по tempfile-каталогу; живого корня "
        "(_REPO) батарея касается только для sys.path",
    "spa_core/monitoring/haystack_origin_census.py":
        "spa_core/tests/test_haystack_origin_census.py — все зовы "
        "`H.measure(Path(tmp.name))` идут по tempfile-каталогу; живой "
        "`REPO_ROOT` служит только адресом фикстурного исходника",
}


def calibrate(repo_root, rows_by_rel: dict[str, Row]) -> dict[str, list[str]]:
    """Предъявить ИЗВЕСТНЫХ членов по обе стороны — ДО печати населения.

    Возвращает перечень расхождений. Непустой перечень означает, что форма
    ОПРОВЕРГНУТА: звать её мерой класса нельзя.
    """
    lost: list[str] = []
    for rel, address in sorted(KNOWN_WITH_PROBE.items()):
        row = rows_by_rel.get(rel)
        if row is None:
            lost.append(f"{rel}: известный НЕ-член вне переписи (проба: {address})")
        elif row.outcome != HAS_PROBE:
            lost.append(f"{rel}: форма не нашла ИЗВЕСТНОЙ пробы ({address}) — "
                        f"исход {row.outcome}/{row.rod}")
    for rel, why in sorted(KNOWN_WITHOUT_PROBE.items()):
        row = rows_by_rel.get(rel)
        if row is None:
            lost.append(f"{rel}: известный член вне переписи ({why})")
        elif row.outcome != NO_PROBE:
            lost.append(f"{rel}: форма объявила пробу там, где её вычитали "
                        f"отсутствующей ({why}) — исход {row.outcome}")
    return {"lost": lost}


def calibrated_measure(repo_root, subjects: Optional[Iterable[str]] = None) -> Census:
    """Перепись, которая ОТКАЗЫВАЕТ, пока известные члены не предъявлены.

    Это и есть исполнение правила G1029 п. 2 на самом себе: прибор, печатающий
    население класса без предъявления известного члена, был бы ровно тем
    дефектом, который он мерит.
    """
    root = pathlib.Path(repo_root)
    if subjects is None:
        subjects, source = surface_subjects(root)
    else:
        subjects, source = list(subjects), "вход"
    extra = [rel for rel in list(KNOWN_WITH_PROBE) + list(KNOWN_WITHOUT_PROBE)
             if rel not in subjects and (root / rel).exists()]
    census = measure(root, list(subjects) + extra, surface_source=source)
    by_rel = {row.rel: row for row in census.rows}
    verdict = calibrate(root, by_rel)
    if verdict["lost"]:
        raise Refused(
            "ФОРМА ОПРОВЕРГНУТА известными членами — население НЕ ПЕЧАТАЕТСЯ:\n  "
            + "\n  ".join(verdict["lost"]))
    # приборы, добавленные ТОЛЬКО ради калибровки, из населения вычитаются:
    # иначе число отвечало бы о поверхности плюс мой список, а не о поверхности.
    if extra:
        census.rows = [row for row in census.rows if row.rel not in set(extra)]
        census.population = len(census.rows)
        census.counts = {o: sum(1 for r in census.rows if r.outcome == o)
                         for o in OUTCOMES}
        census.rods = {rod: sum(1 for r in census.rows if r.rod == rod)
                       for rod in NO_PROBE_RODS + UNMEASURED_RODS}
        census.item_forms = {f: sum(1 for r in census.rows for p in r.probes
                                    if p.item_form == f) for f in ITEM_FORMS}
    return census


# ───────────────────────────── отчёт ─────────────────────────────────────────


def as_json(census: Census) -> dict:
    return {
        "schema": "spa-known-member-probe-census/1",
        "population": census.population,
        "counts": dict(census.counts),
        "rods": dict(census.rods),
        "item_forms": dict(census.item_forms),
        "path_roles": dict(census.path_roles),
        "mention_bindings": [
            {"rel": rel, "battery": battery, "why": why}
            for rel, battery, why in census.mention_bindings],
        "unread_bindings": [
            {"rel": rel, "battery": battery, "why": why}
            for rel, battery, why in census.unread_bindings],
        "surface_source": census.surface_source,
        "unparsed_batteries": dict(census.unparsed_batteries),
        "rows": [
            {
                "rel": row.rel, "outcome": row.outcome, "rod": row.rod,
                "batteries": list(row.batteries), "doors": list(row.doors),
                "reason": row.reason,
                "probes": [
                    {"battery": p.battery, "test": p.test,
                     "item_form": p.item_form, "item": p.item,
                     "assertion": p.assertion}
                    for p in row.probes
                ],
            }
            for row in census.rows
        ],
    }


def format_report(census: Census, limit: int = 20) -> str:
    """Человеческая строка. Ноль НИКОГДА не печатается как «чисто»."""
    lines = [
        f"приборов без пробы «ЖИВОЕ дерево + ИЗВЕСТНЫЙ член»: "
        f"{census.counts.get(NO_PROBE, 0)} из {census.population} "
        f"(поверхность: {census.surface_source})",
        f"  исходы: проба есть {census.counts.get(HAS_PROBE, 0)} · "
        f"пробы нет {census.counts.get(NO_PROBE, 0)} "
        f"(батареи нет вовсе {census.rods.get(BATTERY_ABSENT, 0)} · "
        f"батарея без пробы {census.rods.get(BATTERY_WITHOUT_PROBE, 0)}) · "
        f"НЕ ИЗМЕРЕНО {census.counts.get(UNMEASURED, 0)}",
        f"  формы имени члена у найденных проб: "
        + " · ".join(f"{form} {census.item_forms.get(form, 0)}" for form in ITEM_FORMS),
        "  ⚠️ ответ есть ВЕРХНЯЯ граница класса: форма пробы закрыта перечнями, "
        "и настоящая проба в неузнанной форме попадает в «пробы нет»",
        f"  роль литерала-пути у привязок (ADR-1295): инструмент "
        f"{census.path_roles.get(ROLE_TOOL, 0)} · УПОМИНАНИЕ (привязка снята) "
        f"{census.path_roles.get(ROLE_MENTION, 0)} · НЕ РАЗОБРАНО (привязка "
        f"ОСТАВЛЕНА, верх вилки) {census.path_roles.get(ROLE_UNREAD, 0)}",
    ]
    if census.mention_bindings:
        lines.append(f"  снятые привязки-УПОМИНАНИЯ поимённо "
                     f"({len(census.mention_bindings)}):")
        for rel, battery, why in census.mention_bindings[:limit]:
            lines.append(f"     {rel} ← {battery} ({why})")
        if len(census.mention_bindings) > limit:
            lines.append(f"     … и ещё {len(census.mention_bindings) - limit} "
                         "поимённо в `mention_bindings`")
    if census.unparsed_batteries:
        lines.append(f"  НЕ ИЗМЕРЕНО (батарей не разобрано): "
                     f"{len(census.unparsed_batteries)}")
        for battery, why in sorted(census.unparsed_batteries.items())[:5]:
            lines.append(f"     {battery} — {why}")
    members = [row for row in census.rows if row.outcome == NO_PROBE]
    for row in members[:limit]:
        lines.append(f"  [{row.rod}] {row.rel} — {row.reason}")
    if len(members) > limit:
        lines.append(f"  … и ещё {len(members) - limit} поимённо в `rows`")
    lines.append("  ADVISORY: прибор только ЧИТАЕТ дерево и ничего не чинит")
    return "\n".join(lines)
