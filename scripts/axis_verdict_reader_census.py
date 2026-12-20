#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ВЕРДИКТ ОСИ, ОБЪЯВЛЕННЫЙ И НЕ ПРОЧИТАННЫЙ НИКЕМ — перепись класса ADR-1313.

ЗАЧЕМ. `ADR-1313` (цикл #1493) нашёл у одного производителя
(`scripts/dynamic_import_battery_census.py`) ТРИ находки сразу: вердикт оси
РОДА доставался жёстким индексом, у оси СУЖЕНИЯ не было читателя ВООБЩЕ, а
ветка «ось НЕ ИЗМЕРЕНА» была НЕДОСТИЖИМА в любой сцене. И сам же объявил
предел своего замера вслух:

> «**Население класса „вердикт оси объявлен и не читается НИКЕМ" за пределами
> этого производителя НЕ ИЗМЕРЕНО** — нулём это не считается. Замер 19.12
> отвечает о ШЕСТИ ключах ОДНОГО файла.»

**Прибора у того замера не было ни одного.** Таблица шести ключей в ADR-1313
снята руками и живёт только в ПРОЗЕ решения: `scripts/axis_verdict_reader_census.py`
объявлен файлами цикла #1493 и на origin НЕ ПРИЕХАЛ (сессия умерла), а в её
рабочем дереве `/private/tmp/c1493` его нет вовсе — то есть он не был написан.
Перемерить «читателей нет» было нечем, и через сутки проза о шести ключах стала
неотличима от замера. Этот прибор и есть та перепись.

Он НИЧЕГО не чинит — он только ЧИТАЕТ дерево и называет поимённо каждый вердикт
оси, который объявлен производителем и которого не спрашивает НИ ОДИН файл,
кроме самого производителя.

## Что здесь считается ВЕРДИКТОМ ОСИ (род меряется, а не выводится из имени)

Урок `ADR-1309` дословно: **находку даёт АДРЕС зова, а не имя ключа.** Мерка
«ключ оканчивается на `_axis`» есть ВЕРХНЯЯ граница и ничего больше — замер
ADR-1313 по 69 переписям `scripts/` дал ею 7 позиций, из которых ЧТЕНИЕ
оставило 2 вердикта, а 5 оказались КОЛЛЕКЦИЯМИ (`blind_to_name_axis` ×3,
`producers_without_axis` ×2): население оси, а не её вердикт. Поэтому род
значения здесь ИЗМЕРЯЕТСЯ у производителя, по значению, которое он кладёт:

====================== =========================================== ==============
род                    что кладёт производитель                    предмет?
====================== =========================================== ==============
`verdict`              строка · f-строка · «да/нет» · зов местной   **ДА**
                       двери, все возвраты которой такого же рода
`collection`           список · множество · кортеж · включение      нет
`nested`               словарь (ось-ОБЪЕКТ, а не её вердикт)        нет
`number`               число · `len(...)` · арифметика              нет
`callable`             функция · класс · лямбда (РЕЕСТР кладёт       нет
                       вызываемое, а не вердикт)
`unparsed`             разобрать не вышло — ПРИЧИНА НАЗВАНА         НЕ ИЗМЕРЕНО
====================== =========================================== ==============

Род `unparsed` нулём не считается и в предмет не складывается: он даёт ВЕРХНИЙ
край вилки (инв. #17).

**ВЫБОР (`a or b`, `a if c else b`) разбирается ПОВЕТВЕННО, и не разобранная
ветвь есть ТРЕТИЙ ИСХОД всего выбора** (`ADR-1318`). Отбросить её и объявить род
по оставшимся значило бы ответить о выражении, половины которого мера не видела;
цена этого ИЗМЕРЕНА — на вершине `a6dd32b1c` такой отброс РОДИЛ находку
«производители `cause_axis` кладут РАЗНЫЕ рода», которой в мире не было.

## СВЯЗЫВАНИЕ ИМЕНИ — форма, а не только присваивание (`ADR-1320`)

Хоп «имя → род значения» спрашивает карту имён области, и до 20.12 эту карту
набирали РОВНО две формы — `Assign` и `AnnAssign`. Всё остальное, чем Python
связывает имя (`def`, `class`, ПАРАМЕТР, РАСПАКОВКА, `for`, `with … as`,
`except … as`, `import`, `+=`, `:=`, `case … as`, `global`), карте было
невидимо, и мера отвечала про такое имя **«в этой области не связывается ни
одним присваиванием»**. Претензия ЛОЖНА: имя связано, просто другой формой, —
и ошибается она в сторону «не измерено», то есть тише красного.

Цена ИЗМЕРЕНА на вершине `e440ea18a`: из 12 ключей «НЕ ИЗМЕРЕНО» ярлык «имя не
связано в этой области» несли **4**, и ни один из четырёх не был не связан —
`peg_axis`/`bridge_axis` связаны `def` (реестр проб кладёт ФУНКЦИЮ),
`worker_axis` — РАСПАКОВКОЙ присваивания, `form_axis` — ПАРАМЕТРОМ.

Поэтому форма связывания — **ПОЛЕ описателя**, и у каждой формы СВОЙ исход:

* `def` · `class` · лямбда ⇒ род `callable` — **«не вердикт»**, а не слепота:
  реестр кладёт вызываемое, и вердиктом оно не станет ни на каком хопе;
* РАСПАКОВКА (`a, b = f()`) ⇒ тот же разбор, что у индекса (`f()[1]`), —
  **дверь ОДНА** (:func:`_element_kind`); своя копия разошлась бы с первой, и
  один производитель читался бы по-разному в зависимости от записи автора;
* ПАРАМЕТР ⇒ третий исход с ПРИЧИНОЙ `имя связано параметром`: значение кладёт
  вызывающий, и угадать его за него — ровно та догадка, против которой стои́т
  предел хопа;
* `import` ⇒ `дверь не в этом модуле` — тот же ярлык, что у чужого зова;
* остальные формы ⇒ `форма связывания не разобрана`, С НАЗВАННОЙ формой.

**«Имя не связано» остаётся — но теперь это ПРАВДА:** ярлык получает только имя,
которого в области не связывает НИ ОДНА форма (свободная переменная, глобаль без
присваивания). Обе половины предъявлены пробами, и прежние сцены трёх проб были
ИСПРАВЛЕНЫ, а не ослаблены (инв. #16): они брали «несвязанным» имя `given`,
которое на деле было ПАРАМЕТРОМ, — ложной была предпосылка сцены, а не
утверждение пробы.

## Кто здесь считается ПРОИЗВОДИТЕЛЕМ, и почему СЦЕНА им не является

Ключ кладут в ДВУХ разных смыслах, и склеить их нельзя. `measure()` боевого
модуля кладёт вердикт **о дереве**; дословно та же строка в тест-файле кладёт
вердикт **в сцену** — и сцена есть ровно тот контроль, отсутствие которого мы
ищем. Замер: `form_axis` на вершине `3f8071b4a` стоит ключом словаря и у
производителя (`dynamic_import_battery_census.py:174`), и у СЦЕНЫ
(`test_remainder_form_field.py:447`). Посчитай сцену производителем — и
читатели той же сцены (строки 360–361) окажутся «внутри производителя», то
есть ПОЧИНЕННАЯ ось снова прочтётся как предмет. Это и есть fail-OPEN наоборот:
мерка объявила бы находкой то, что исправлено.

Поэтому производитель — файл ВНЕ тестов (`tests/` в пути либо имя `test_*.py`),
кладущий ключ. Ключ, который кладут ТОЛЬКО тесты, получает свой род
`scene_only`: предметом он не является и НАЗВАН вслух.

## Кто здесь считается ЧИТАТЕЛЕМ, и у чтения ДВЕ СИЛЫ

Читатель — любой файл, КРОМЕ производителя, который ключ спрашивает:

* **СИЛЬНОЕ чтение** — `doc["ключ"]` (`ast.Subscript` с литеральным ключом) либо
  литерал ключа аргументом зова (`observed(doc, "ключ", kind=str)`). Ровно эти
  две формы мерил ADR-1313.
* **СЛАБОЕ чтение** — литерал ключа элементом кортежа/списка/множества
  (`for key in ("form_axis", "prefix_axis", "leaf_axis")`). Утверждения о
  ЗНАЧЕНИИ здесь нет, но и тишиной это не является: на вершине `3f8071b4a`
  ровно такой строкой (`test_remainder_form_field.py:397`) три оси проверяются
  на зов канонической `observed`.

Предмет — **ноль чтений ОБЕИХ сил**. Род `mentioned_only` (слабые есть,
сильных нет) назван отдельно и даёт ВЕРХНИЙ край вилки: сложи его с предметом —
и «контроль слабоват» стало бы неотличимо от «контроля нет», то есть починка
«усилить утверждение» читалась бы как ненайденная.

## Охват — ВХОД, а не константа

Урок `ADR-1219`: прибор с зашитым охватом отвечает о поверхности, которой не
видел, и спросить «а в другом каталоге?» нельзя. Охват называется
`--surface-root` (можно несколько раз), умолчание ПЕЧАТАЕТСЯ.

## Известные члены — калибровка, а не украшение

`ADR-1305`/`ADR-1306` объявили `form_axis`, `form_axis_measured`, `prefix_axis`;
`ADR-1313` закрыл их читателями. Мера обязана ВИДЕТЬ их в своей поверхности —
потеряла хоть одного ⇒ **ОТКАЗ код 2**: при такой форме число предмета есть
ответ о поверхности, которой она не видела. Сам ВЕРДИКТ известного члена
(предмет он сегодня или чист) при этом только ПЕЧАТАЕТСЯ и отказа не даёт —
иначе мера краснела бы на ВЕРНОМ состоянии починенного дерева.

Различение в обе стороны снято ДИФФЕРЕНЦИАЛЬНО, на НАСТОЯЩИХ байтах: вершина
`9054e80dc` (названа приёмкой ADR-1313 как «чистая вершина» ДО починки) против
`3f8071b4a`. Проба `the_axis_tells_the_fixed_tip_from_the_broken_one` держит
обе стороны.

## Чего прибор НЕ знает

* **ВЕРНОСТЬ чтения не судится.** Читатель, который ключ спрашивает и ничего о
  нём не утверждает, этой мерой зачтётся за читателя — дословная оговорка
  ADR-1313.
* **Один хоп.** Чтение ключа за общим помощником числится вне поверхности (та
  же граница, что у сторожа претензии `injected-clock`).
* **Ключ, собранный из переменной**, мерке невидим — она требует литерала.
* **Имя — ВЕРХНЯЯ граница, а не предмет.** Вердикт оси, чей ключ не кончается
  на `_axis`, этой мерой не судится вовсе, и население такой формы
  НЕ ИЗМЕРЕНО — нулём это не считается.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import json
import pathlib
import sys

_HERE = pathlib.Path(__file__).resolve().parent
if str(_HERE.parent) not in sys.path:  # pragma: no cover - путь к пакету
    sys.path.insert(0, str(_HERE.parent))

from spa_core.utils.observation import observed  # noqa: E402

#: Умолчание охвата. НЕ константа меры — вход `--surface-root` его перекрывает.
DEFAULT_SURFACE = ("scripts", "spa_core", "tests", "studio_shell", "research")

#: Умолчание предела ХОПА. НЕ константа меры — вход `--max-hops` его
#: перекрывает, а выбранное значение ПЕЧАТАЕТСЯ (урок ADR-1219 про охват:
#: прибор с зашитым пределом отвечает о поверхности, которой не видел, и
#: спросить «а что ЗА пределом?» нечем). Замер 20.12 (ADR-1319): подъём 1 → 2
#: меняет вердикт 5 ключей из 17, а 2 → 3 → 4 не меняет НИ ОДНОГО, то есть
#: класс НАСЫЩАЕТСЯ на втором хопе; умолчание выбрано ЗАМЕРОМ, а не круглым
#: числом.
#:
#: ⚠️ **Насыщение ПЕРЕМЕРЕНО после `ADR-1320` и СМЕСТИЛОСЬ:** с формами
#: связывания тот же замер даёт «НЕ ИЗМЕРЕНО» **16 · 12 · 11 · 11** на хопах
#: 1 · 2 · 3 · 4, то есть насыщает класс ТРЕТИЙ хоп, а не второй. Умолчание
#: тем циклом НЕ двинуто намеренно (прицепная починка смешала бы два
#: дифференциала) — сдвиг объявлен НАЗВАННЫМ долгом ADR-1320. Строка выше
#: оставлена дословно: она верна КАК ЗАМЕР СВОЕГО ДНЯ и как причина, по
#: которой умолчание равнялось 2 до 20.12.
#:
#: **Сдвиг ИСПОЛНЕН `ADR-1321` (цикл #1501), и он СВОЙ замер, а не перепечатка
#: чужого.** Долг ADR-1320 велел перемерить прежде, чем двигать («число 11
#: снято на дереве `c1500`, а не вечно»). Перемерено СВОИМ зовом на СВЕЖЕМ
#: дереве `597a47993` (охват-умолчание, файлов 6028, НЕ РАЗОБРАНО 0):
#:
#: | предел | НЕ ИЗМЕРЕНО | из них ярлык «предел хопа» | читается |
#: |---|---|---|---|
#: | 1 | 16 | 13 | 9 |
#: | 2 | 12 | **1** | 9 |
#: | **3** | **11** | **0** (ЗАМЕР нуля) | 9 |
#: | 4 | 11 | 0 | 9 |
#: | 5 | 11 | 0 | 9 |
#:
#: Строки отчёта при 3, 4 и 5 СОВПАЛИ побайтово (кроме самого поля
#: `max_hops`) — класс насыщается ТРЕТЬИМ хопом, и это ЗАМЕР, а не круглое
#: число. Больше трёх не берётся по той же причине: четвёртый и пятый хоп не
#: меняют НИ ОДНОГО вердикта, то есть покупают только время.
#:
#: Что сдвиг КУПИЛ: ключ `pairing_axis` перестал быть «НЕ ИЗМЕРЕНО» и получил
#: НАЗВАННЫЙ род (`nested` — «не вердикт»), то есть вилка населения предмета
#: сузилась **0 … 12 → 0 … 11**, а ярлык «предел хопа» стал ЗАМЕРЕННЫМ НУЛЁМ.
#: Чего НЕ купил: остальные 11 упираются в ДРУГИЕ причины (`BLOCKS`), и
#: глубиной они не лечатся — их названо поимённо в отчёте.
DEFAULT_MAX_HOPS = 3

#: ПРИЧИНА, по которой род не разобран, — ПОЛЕ с замкнутым словарём, а не
#: проза (дословный урок ADR-1305: род остатка был ПРОЗОЙ, и читатель доставал
#: его ПОДСТРОКОЙ). Без поля вопрос «сколько „не разобрано" упирается в ПРЕДЕЛ
#: ХОПА, а сколько во что-то другое» задать было нечем: заказ G1271 п. 5
#: утверждал «все 17 упираются в предел хопа», а замер 20.12 нашёл ПЯТЬ.
BLOCK_HOP = "предел хопа"
BLOCK_FOREIGN = "дверь не в этом модуле"
BLOCK_BINDING = "имя не связано в этой области"
BLOCK_INDEX = "индекс не разрешается"
BLOCK_FORM = "форма значения не разобрана"
BLOCK_MIXED = "рода РАЗНЫЕ"
BLOCK_NO_PRODUCER = "боевого производителя нет"
#: `ADR-1320`: имя, связанное НЕ присваиванием, прежде получало ярлык
#: `BLOCK_BINDING` — то есть ЛОЖНУЮ причину. Две новые причины различают то,
#: что склеивала одна: значение кладёт ВЫЗЫВАЮЩИЙ (параметр) и значение
#: объявлено формой, рода у которой нет (обход, контекст, захват, `+=`).
BLOCK_PARAM = "имя связано параметром"
BLOCK_BIND_FORM = "форма связывания не разобрана"
#: `ADR-1322`: ярлык `BLOCK_FOREIGN` доставался ЛЮБОМУ зову, чьего имени нет
#: среди модульных `def`, — то есть ПРЕДПОЛАГАЛСЯ, а не мерился. Замер 20.12
#: разложил носившую его группу из ЧЕТЫРЁХ ключей: `day_axis` ввезён импортом
#: (ярлык ВЕРЕН), а три остальных — `cause_axis` (`row.get(...)` — зов МЕТОДА),
#: `schedule_axis` (`next(...)` — ВСТРОЕННАЯ дверь) и `worker_axis` (`worker`
#: — ПАРАМЕТР окружающей функции) — носили ЛОЖНУЮ причину. Ошибка шла в
#: ОПАСНУЮ сторону: она звала следующий цикл чинить «один хоп через
#: помощника», которого у трёх из четырёх нет вовсе.
BLOCK_METHOD = "зов метода — не местная дверь"
BLOCK_BUILTIN = "дверь встроена в язык"
BLOCKS = (BLOCK_HOP, BLOCK_FOREIGN, BLOCK_BINDING, BLOCK_INDEX, BLOCK_FORM,
          BLOCK_MIXED, BLOCK_NO_PRODUCER, BLOCK_PARAM, BLOCK_BIND_FORM,
          BLOCK_METHOD, BLOCK_BUILTIN)

#: Хвосты ключа, по которым набирается ПОВЕРХНОСТЬ (верхняя граница, не предмет).
KEY_SUFFIXES = ("_axis", "_axis_measured")

KIND_VERDICT = "verdict"
KIND_COLLECTION = "collection"
KIND_NESTED = "nested"
KIND_NUMBER = "number"
#: `ADR-1320`: реестр (`{"peg_axis": probe_peg_axis}`) кладёт ВЫЗЫВАЕМОЕ.
#: Вердиктом оно не станет ни на каком хопе, поэтому это НАЗВАННЫЙ род «не
#: вердикт», а не третий исход: третий исход обещал бы, что глубже ответ есть.
KIND_CALLABLE = "callable"
KIND_UNPARSED = "unparsed"

#: ФОРМЫ СВЯЗЫВАНИЯ имени (`ADR-1320`). Поле описателя, а не проза: без него
#: вопрос «связано ли имя вообще» отвечался подстрокой «присваивание».
BIND_EXPR = "выражение присваивания"
BIND_FUNC = "def"
BIND_CLASS = "class"
BIND_PARAM = "параметр"
BIND_UNPACK = "распаковка присваивания"
BIND_UNPACK_NESTED = "вложенная распаковка"
BIND_STAR = "звёздная цель распаковки"
BIND_IMPORT = "импорт"
BIND_LOOP = "элемент обхода `for`"
BIND_WITH = "контекст `with … as`"
BIND_EXCEPT = "пойманное исключение"
BIND_AUG = "дополнение на месте (`+=`)"
BIND_MATCH = "захват `match … as`"
BIND_SCOPE = "объявление `global`/`nonlocal`"

#: ФОРМА связывания → ПРИЧИНА, которой она объясняет невзятую дверь зова
#: (`ADR-1322`). Словарь НЕ выдумывает новых причин: у параметра и у импорта
#: они уже есть (`ADR-1320`), а всякая иная форма честно отвечает «форма
#: связывания не разобрана» — у ДВЕРИ спрашивают не род значения, а кто её
#: объявил.
_CALLEE_FORM_BLOCK = {BIND_PARAM: BLOCK_PARAM, BIND_IMPORT: BLOCK_FOREIGN}

VERDICT_SUBJECT = "ПРЕДМЕТ"
VERDICT_MENTIONED = "упомянут, но не спрошен"
VERDICT_READ = "читается"
VERDICT_SCENE_ONLY = "кладут только сцены"
VERDICT_NOT_A_VERDICT = "не вердикт"
VERDICT_UNMEASURED = "НЕ ИЗМЕРЕНО"

#: Известные члены класса: ключ → ADR, который его объявил. Присутствие КАЖДОГО
#: в поверхности есть калибровка; его сегодняшний вердикт — замер.
#:
#: **Имена СОБРАНЫ ИЗ ЧАСТЕЙ намеренно, и это не украшение.** Литерал
#: `"form_axis"` в ЭТОМ файле сделал бы прибор ПРОИЗВОДИТЕЛЕМ собственного
#: известного члена (ключ словарного литерала), а набор кортежем — его СЛАБЫМ
#: ЧИТАТЕЛЕМ. В обоих случаях мера слепнет РОВНО на своём якоре: замер на
#: вершине `9054e80dc` с литералами показал `scripts/axis_verdict_reader_census.py:151`
#: вторым производителем `form_axis` рядом с настоящим. Контроль —
#: `the_prober_does_not_speak_its_own_anchors`.
_AXIS = "_axis"
_MEASURED = "_axis_measured"
KNOWN_MEMBERS = {
    "form" + _AXIS: "ADR-1305",
    "form" + _MEASURED: "ADR-1305",
    "prefix" + _AXIS: "ADR-1306",
}

_BOOL_CALLS = frozenset({"all", "any", "bool", "isinstance"})
_STR_CALLS = frozenset({"str", "format", "repr"})
_COLLECTION_CALLS = frozenset({"sorted", "list", "set", "tuple", "frozenset"})
_NUMBER_CALLS = frozenset({"len", "sum", "min", "max", "round", "int", "float"})

#: ВСТРОЕННЫЕ имена спрашиваются У ЯЗЫКА (`dir(builtins)`), а не набираются
#: списком (`ADR-1322`). Набранный список отвечал бы «кто сегодня пришёл в
#: голову автору», и всякое имя, забытое в нём, получало бы ЛОЖНУЮ причину
#: «объявлен не в этом модуле» — ровно тот дефект, против которого эта причина
#: и заведена.
_BUILTIN_NAMES = frozenset(dir(builtins))


def is_test_path(rel: str) -> bool:
    """Тест ли это. Сцена не является производителем (см. докстринг)."""
    parts = pathlib.PurePosixPath(rel).parts
    return "tests" in parts or pathlib.PurePosixPath(rel).name.startswith("test_")


def interesting_key(value: object) -> bool:
    """Попадает ли литерал в ПОВЕРХНОСТЬ (верхняя граница по имени).

    Литерал обязан быть ИМЕНЕМ ключа, а не куском кода: `_axis` без основы,
    `spa_core.monitoring.list_day_axis`, `rec["worker_axis"] = w_axis` — всё
    это строки, кончающиеся на `_axis`, и ни одна ключом не является. Первая
    редакция меры их не отсеивала и выдала 45 «НЕ РАЗОБРАНО» из 62, то есть
    отвечала о СВОЁМ словаре, а не о классе.
    """
    if not isinstance(value, str) or not value.endswith(KEY_SUFFIXES):
        return False
    # Голый суффикс (`_axis`) отсеивается ЭТИМ ЖЕ условием — он начинается с
    # подчёркивания. Отдельный гейт `value not in KEY_SUFFIXES` стоял здесь и
    # СНЯТ как ЭКВИВАЛЕНТНЫЙ: мутация, убравшая его, выжила при 27 зелёных, и
    # равенство доказано построением (оба суффикса начинаются с `_`).
    # Избыточный гейт означает, что мутация любого ОДНОГО выживает.
    return value.isidentifier() and not value.startswith("_")


def _literal_key(node: ast.AST) -> str | None:
    """Литеральный ключ узла-индекса или ``None``. Переменная ключом не является."""
    if isinstance(node, ast.Constant) and interesting_key(node.value):
        return str(node.value)
    return None


def _module_functions(tree: ast.Module) -> dict:
    """Имя → определение местной функции (один хоп разрешения рода)."""
    out: dict = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.setdefault(node.name, node)
    return out


def _returns_of(func: ast.AST) -> list[ast.AST]:
    """Возвращаемые выражения функции (пустые ``return`` отброшены)."""
    return [n.value for n in ast.walk(func)
            if isinstance(n, ast.Return) and n.value is not None]


def _target_names(target: ast.AST) -> list[str]:
    """Имена, которые связывает цель присваивания/обхода (вложенные тоже)."""
    return [node.id for node in ast.walk(target) if isinstance(node, ast.Name)]


def _name_bindings(scope: ast.AST) -> dict:
    """Имя → ОПИСАТЕЛИ связываний В ЭТОЙ области: `(форма, нагрузка)`.

    Нужен ОДИН хоп: производитель сплошь и рядом кладёт `{"x_axis": verdict}`,
    где `verdict` связан строкой двумя строками выше. Без этого хопа мера
    отвечала «значение связано именем» у двадцати с лишним ключей, то есть
    прятала за третьим исходом ровно ту форму, которая в классе преобладает.

    **ФОРМА связывания — часть описателя** (`ADR-1320`). До 20.12 карту имён
    набирали ровно две формы, и имя, связанное `def`, ПАРАМЕТРОМ или
    РАСПАКОВКОЙ, получало ЛОЖНУЮ причину «не связывается ни одним
    присваиванием»: замер на `e440ea18a` нашёл такой ярлык у ЧЕТЫРЁХ ключей из
    четырёх носивших его. Теперь каждая форма НАЗВАНА, и ярлык «имя не связано»
    достаётся только имени, которого не связывает НИ ОДНА форма.
    """
    out: dict = {}

    def put(name: str, form: str, payload: object = None) -> None:
        out.setdefault(name, []).append((form, payload))

    def unpack(target: ast.AST, value: ast.AST) -> None:
        """Цели распаковки — ПО МЕСТУ: `a, b = f()` даёт `b` элементом 1.

        Место есть единственное, что отличает `a` от `b`; сложи их — и род
        одного элемента стал бы утверждением о другом.
        """
        for index, elt in enumerate(target.elts):
            if isinstance(elt, ast.Name):
                put(elt.id, BIND_UNPACK, (value, index))
            elif isinstance(elt, ast.Starred):
                for name in _target_names(elt.value):
                    put(name, BIND_STAR)
            else:
                # Вложенная распаковка: место внешнего элемента известно, а
                # разбор его внутренностей — нет. Форма НАЗВАНА, а не молчит.
                for name in _target_names(elt):
                    put(name, BIND_UNPACK_NESTED)

    if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
        args = scope.args
        for arg in (list(getattr(args, "posonlyargs", [])) + list(args.args)
                    + list(args.kwonlyargs)
                    + [a for a in (args.vararg, args.kwarg) if a is not None]):
            put(arg.arg, BIND_PARAM)

    for node in ast.walk(scope):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)) and node is not scope:
            put(node.name,
                BIND_CLASS if isinstance(node, ast.ClassDef) else BIND_FUNC,
                node)
            continue
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    put(target.id, BIND_EXPR, node.value)
                elif isinstance(target, (ast.Tuple, ast.List)):
                    unpack(target, node.value)
                elif isinstance(target, ast.Starred):
                    for name in _target_names(target.value):
                        put(name, BIND_STAR)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) \
                and node.value is not None:
            put(node.target.id, BIND_EXPR, node.value)
        elif isinstance(node, ast.NamedExpr) and isinstance(node.target, ast.Name):
            put(node.target.id, BIND_EXPR, node.value)
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
            put(node.target.id, BIND_AUG)
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            for name in _target_names(node.target):
                put(name, BIND_LOOP)
        elif isinstance(node, ast.withitem) and node.optional_vars is not None:
            for name in _target_names(node.optional_vars):
                put(name, BIND_WITH)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            put(node.name, BIND_EXCEPT)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                put(alias.asname or alias.name.split(".")[0], BIND_IMPORT)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            for name in node.names:
                put(name, BIND_SCOPE)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            put(node.name, BIND_MATCH)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            put(node.rest, BIND_MATCH)
    return out


def callee_block(func_node: ast.AST, name: str, funcs: dict,
                 names: dict) -> tuple[str, str] | None:
    """ПРИРОДА двери, которую прибор не взял, — ИЗМЕРЕННАЯ, а не предполагаемая.

    Отдаёт `(почему, ПРИЧИНА)` либо `None`, когда дверь МЕСТНАЯ и её можно
    открыть. Дверь ОДНА на обоих читателей зова (`value_kind` и
    `_element_kind`): разойдись они — один и тот же производитель получал бы
    РАЗНУЮ причину в зависимости от того, записал автор `f()` или `a, b = f()`,
    а `ADR-1322` нашёл предмет именно во второй форме (`worker_axis`).

    Порядок вопросов — не вкусовой, каждый шаг покупает своё различение:

    1. **Зов МЕТОДА** (`obj.name()`) к модульным `def` отношения не имеет
       вовсе. Прежде `.attr` искали среди них, и это ошибалось В ДВЕ СТОРОНЫ:
       имени не нашлось ⇒ ЛОЖНАЯ причина «объявлен не в этом модуле»
       (`cause_axis`: `row.get(...)`), имя совпало с местной функцией ⇒ ответ
       о СОВСЕМ ДРУГОЙ двери, уверенно ложный род. Замер 20.12: совпадений
       имени метода с модульной функцией в дереве **40 051**, и ни одно из них
       не есть та дверь, которую зовут.
    2. **Местная `def`** — её и открываем (`None`), поведение не меняется ни
       одним вердиктом.
    3. **Имя, связанное В ЭТОЙ ОБЛАСТИ** — причину даёт ФОРМА связывания:
       параметр и импорт имеют свои (`ADR-1320`), прочее названо как форма.
       Карта имён уже набрана, и не спросить её значило бы объявить чужой
       дверью то, что объявлено двумя строками выше.
    4. **Встроенная дверь языка** (`next`, `getattr`, …) не объявлена НИ ОДНИМ
       модулем дерева — звать «иди за импортом» тут не за чем, и это отдельное
       состояние, а не частный случай чужого модуля.
    5. Иначе — дверь и правда в другом модуле.
    """
    if isinstance(func_node, ast.Attribute):
        return (f"зов МЕТОДА `.{name}()` — имя взято у объекта, "
                "а не у модульной двери", BLOCK_METHOD)
    if name in funcs:
        return None
    bound = names.get(name) if names else None
    if bound:
        forms = sorted({form for form, _payload in bound})
        block = (_CALLEE_FORM_BLOCK.get(forms[0], BLOCK_BIND_FORM)
                 if len(forms) == 1 else BLOCK_BIND_FORM)
        return (f"дверь `{name}()` связана в этой области формой "
                f"«{' · '.join(forms)}» — где она объявлена, форма не говорит",
                block)
    if name in _BUILTIN_NAMES:
        return (f"`{name}()` — ВСТРОЕННАЯ дверь языка, её не объявляет "
                "ни один модуль дерева", BLOCK_BUILTIN)
    return (f"`{name}()` объявлен не в этом модуле", BLOCK_FOREIGN)


def _binding_kind(binding: tuple, funcs: dict, depth: int, names: dict,
                  max_hops: int) -> tuple[str, str, str | None]:
    """РОД значения, которым имя связано ЭТОЙ формой.

    У каждой формы свой исход, и склеить их нельзя: `def` даёт НАЗВАННЫЙ род
    «не вердикт», параметр — третий исход с причиной «значение кладёт
    вызывающий», распаковка — тот же разбор, что индекс.
    """
    form, payload = binding
    if form == BIND_EXPR:
        return value_kind(payload, funcs, depth, names, max_hops)
    if form in (BIND_FUNC, BIND_CLASS):
        return (KIND_CALLABLE,
                f"имя связано `{form}` — реестр кладёт ВЫЗЫВАЕМОЕ, а не вердикт",
                None)
    if form == BIND_STAR:
        return (KIND_COLLECTION,
                "звёздная цель распаковки — всегда список", None)
    if form == BIND_UNPACK:
        value, index = payload
        if depth >= max_hops:
            return (KIND_UNPARSED,
                    _hop_why(f"элемент {index} распаковки", max_hops), BLOCK_HOP)
        kind, why, block = _element_kind(value, index, funcs, depth, names,
                                         max_hops)
        return kind, f"{BIND_UNPACK}, элемент {index}: {why}", block
    if form == BIND_IMPORT:
        return (KIND_UNPARSED,
                "имя ввезено импортом — объявлено не в этом модуле",
                BLOCK_FOREIGN)
    if form == BIND_PARAM:
        return (KIND_UNPARSED,
                "имя связано ПАРАМЕТРОМ — значение кладёт вызывающий",
                BLOCK_PARAM)
    return (KIND_UNPARSED,
            f"имя связано формой «{form}» — рода значения она не объявляет",
            BLOCK_BIND_FORM)


def _element_kind(base: ast.AST, index: int, funcs: dict, depth: int,
                  names: dict, max_hops: int) -> tuple[str, str, str | None]:
    """РОД элемента №`index` у значения `base`. Дверь ОДНА.

    Индекс (`f()[0]`) и РАСПАКОВКА (`a, b = f()`) спрашивают ровно одно и то
    же — «что лежит на этом месте». Своя копия разбора у второй формы
    разошлась бы с первой, и один и тот же производитель читался бы
    по-разному в зависимости от того, как автор записал выборку.
    """
    if isinstance(base, (ast.Tuple, ast.List)):
        if index < len(base.elts):
            return value_kind(base.elts[index], funcs, depth, names, max_hops)
        return (KIND_UNPARSED, f"в перечне нет элемента {index}", BLOCK_FORM)
    if isinstance(base, ast.Call) and isinstance(base.func,
                                                 (ast.Name, ast.Attribute)):
        # Зов МЕТОДА в базе выборки прежде падал в общий ответ «база индекса не
        # является зовом местной двери» (`BLOCK_FORM`), которым та же ветвь
        # отвечает и про имя, и про вложенную выборку. `ADR-1322`: природа у
        # него СВОЯ, и спрашивает её та же единственная дверь.
        cname = (base.func.id if isinstance(base.func, ast.Name)
                 else base.func.attr)
        blocked = callee_block(base.func, cname, funcs, names)
        if blocked is not None:
            return (KIND_UNPARSED, blocked[0], blocked[1])
        func = funcs[cname]
        picked: list = []
        for ret in _returns_of(func):
            if isinstance(ret, ast.Tuple) and index < len(ret.elts):
                picked.append(value_kind(ret.elts[index], funcs,
                                         depth + 1, _name_bindings(func),
                                         max_hops))
            else:
                picked.append((KIND_UNPARSED,
                               f"возврат `{cname}()` не кортеж "
                               f"длиной > {index}", BLOCK_FORM))
        kinds = {kind for kind, _why, _b in picked}
        if kinds == {KIND_VERDICT}:
            return (KIND_VERDICT,
                    f"`{cname}()[{index}]` — элемент "
                    "возвращаемого кортежа вердиктов", None)
        if KIND_UNPARSED in kinds or len(kinds) != 1:
            return (KIND_UNPARSED,
                    f"элемент {index} возврата `{cname}()` "
                    f"не разобран: {_inner_why(picked)}",
                    _deepest_block(picked) or BLOCK_MIXED)
        return (kinds.pop(), f"`{cname}()[{index}]` — элемент "
                "возвращаемого кортежа", None)
    return (KIND_UNPARSED, "база индекса не является зовом местной двери",
            BLOCK_FORM)


def value_kind(node: ast.AST, funcs: dict, depth: int = 0,
               names: dict | None = None,
               max_hops: int = DEFAULT_MAX_HOPS) -> tuple[str, str, str | None]:
    """РОД значения, которое производитель кладёт под ключ.

    Отдаёт ТРОЙКУ `(род, почему, ПРИЧИНА-блокировки)`. Третий элемент — поле
    из замкнутого словаря `BLOCKS` у рода `unparsed` и `None` у всех
    остальных: без него «не разобрано» различалось только ПРОЗОЙ, и вопрос
    «сколько ключей упирается в ПРЕДЕЛ ХОПА» приходилось задавать подстрокой
    (урок ADR-1305).

    Хопы: зов местной двери разрешается в род ЕЁ возвратов, местное имя — в род
    выражения, которым его связали. Предел — ВХОД `max_hops`, и дойдя до него
    прибор говорит это вслух третьим исходом с НАЗВАННЫМ пределом, а не
    угадывает. Причина блокировки ПРОПАГИРУЕТСЯ от самой глубокой двери: иначе
    «возвраты `f()` не разобраны» получили бы ярлык «дверь не в этом модуле»
    там, где настоящая причина лежит хопом ниже.
    """
    names = names or {}
    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            return KIND_VERDICT, "строковая константа", None
        if isinstance(node.value, bool):
            return KIND_VERDICT, "«да/нет» константой", None
        if isinstance(node.value, (int, float)):
            return KIND_NUMBER, "числовая константа", None
        if node.value is None:
            return KIND_VERDICT, "`None` — названное отсутствие наблюдения", None
        return (KIND_UNPARSED, f"константа рода {type(node.value).__name__}",
                BLOCK_FORM)
    if isinstance(node, ast.JoinedStr):
        return KIND_VERDICT, "f-строка", None
    if isinstance(node, (ast.UnaryOp, ast.Compare)):
        return KIND_VERDICT, "«да/нет» выражением", None
    if isinstance(node, ast.Dict):
        return KIND_NESTED, "словарь — ось-ОБЪЕКТ, а не её вердикт", None
    if isinstance(node, (ast.List, ast.Set, ast.Tuple, ast.ListComp,
                         ast.SetComp, ast.GeneratorExp, ast.DictComp)):
        return KIND_COLLECTION, "коллекция — население оси, а не её вердикт", None
    if isinstance(node, ast.BinOp):
        return KIND_NUMBER, "арифметика", None
    if isinstance(node, ast.Lambda):
        return (KIND_CALLABLE, "лямбда — ВЫЗЫВАЕМОЕ, а не вердикт", None)
    if isinstance(node, (ast.BoolOp, ast.IfExp)):
        parts = (node.values if isinstance(node, ast.BoolOp)
                 else [node.body, node.orelse])
        seen = [value_kind(p, funcs, depth, names, max_hops) for p in parts]
        # НЕ РАЗОБРАННАЯ ВЕТВЬ ВЫБОРА — ТРЕТИЙ ИСХОД, а не слагаемое, которое
        # отбрасывают (ADR-1318, инв. #17). До 20.12 здесь стояло
        # `kinds.discard(KIND_UNPARSED)`, и мера объявляла род ВЫБОРА, не
        # разобрав одну из его ветвей. Цена ИЗМЕРЕНА: `rep.get("cause_axis")
        # if isinstance(...) else None` отвечал «выбор из вердиктов»,
        # сталкивался с настоящим `nested` соседнего производителя того же
        # ключа и РОЖДАЛ находку «производители кладут РАЗНЫЕ рода», которой в
        # мире не было, — за ней заказ G1270 п. 5 послал следующий цикл. Три
        # соседние ветви того же разбора (зов · имя · индекс) отказывают
        # fail-CLOSED, и только эта — нет; асимметрия и была уликой.
        blind = sorted({why for kind, why, _b in seen if kind == KIND_UNPARSED})
        if blind:
            return (KIND_UNPARSED,
                    "ветвь выбора не разобрана: " + " · ".join(blind),
                    _deepest_block(seen))
        kinds = {kind for kind, _why, _b in seen}
        if kinds == {KIND_VERDICT}:
            return KIND_VERDICT, "выбор из вердиктов", None
        if len(kinds) == 1:
            return kinds.pop(), "выбор из однородных значений", None
        return (KIND_UNPARSED,
                f"выбор из РАЗНЫХ родов: {sorted(kinds)}", BLOCK_MIXED)
    if isinstance(node, ast.Await):
        return value_kind(node.value, funcs, depth, names, max_hops)
    if isinstance(node, ast.Call):
        name = (node.func.id if isinstance(node.func, ast.Name)
                else node.func.attr if isinstance(node.func, ast.Attribute)
                else None)
        if name is None:
            return KIND_UNPARSED, "зов без разрешимого имени", BLOCK_FORM
        if name in _BOOL_CALLS:
            return KIND_VERDICT, f"`{name}()` отвечает «да/нет»", None
        if name in _STR_CALLS:
            return KIND_VERDICT, f"`{name}()` отвечает строкой", None
        if name in _COLLECTION_CALLS:
            return KIND_COLLECTION, f"`{name}()` отвечает коллекцией", None
        if name in _NUMBER_CALLS:
            return KIND_NUMBER, f"`{name}()` отвечает числом", None
        # ПРИРОДА двери спрашивается ПРЕЖДЕ предела хопа, и порядок несёт
        # смысл (`ADR-1322`): предел объясняет только ту дверь, которую прибор
        # МОГ БЫ открыть. Зову метода, встроенной двери и имени, связанному
        # параметром, не поможет никакая глубина, и ярлык «предел хопа» на них
        # звал бы поднять предел — покупку, которая не куплена ничем.
        blocked = callee_block(node.func, name, funcs, names)
        if blocked is not None:
            return (KIND_UNPARSED, blocked[0], blocked[1])
        if depth >= max_hops:
            return (KIND_UNPARSED, _hop_why(f"зов `{name}()`", max_hops),
                    BLOCK_HOP)
        func = funcs[name]
        returns = _returns_of(func)
        if not returns:
            return (KIND_UNPARSED,
                    f"у `{name}()` нет ни одного возврата со значением",
                    BLOCK_FORM)
        seen = [value_kind(r, funcs, depth + 1, _name_bindings(func), max_hops)
                for r in returns]
        kinds = {kind for kind, _why, _b in seen}
        if KIND_UNPARSED in kinds:
            return (KIND_UNPARSED,
                    f"возвраты `{name}()` не разобраны: {_inner_why(seen)}",
                    _deepest_block(seen))
        if len(kinds) == 1:
            only = kinds.pop()
            return only, f"`{name}()` возвращает {only}", None
        if kinds <= {KIND_VERDICT, KIND_NESTED} and KIND_NESTED in kinds:
            return (KIND_NESTED,
                    f"`{name}()` возвращает и словарь, и вердикт", None)
        return (KIND_UNPARSED,
                f"возвраты `{name}()` РАЗНОГО рода: {sorted(kinds)}",
                BLOCK_MIXED)
    if isinstance(node, ast.Name):
        if depth >= max_hops:
            return (KIND_UNPARSED, _hop_why(f"имя `{node.id}`", max_hops),
                    BLOCK_HOP)
        bound = names.get(node.id)
        if not bound:
            # ТЕПЕРЬ ЭТО ПРАВДА (ADR-1320): карту имён набирают ВСЕ формы
            # связывания, поэтому ярлык достаётся только свободному имени.
            # Прежде его получало и имя, связанное `def`/параметром/
            # распаковкой, — ложная причина, ошибавшаяся в сторону
            # «не измерено», то есть тише красного.
            return (KIND_UNPARSED,
                    f"имя `{node.id}` в этой области не связывается НИ ОДНОЙ "
                    "формой", BLOCK_BINDING)
        seen = [_binding_kind(b, funcs, depth + 1, names, max_hops)
                for b in bound]
        kinds = {kind for kind, _why, _b in seen}
        if KIND_UNPARSED in kinds:
            return (KIND_UNPARSED,
                    f"связывание имени `{node.id}` не разобрано: "
                    f"{_inner_why(seen)}",
                    _deepest_block(seen))
        if len(kinds) == 1:
            only = kinds.pop()
            return (only, f"имя `{node.id}` связано значением рода {only}",
                    None)
        return (KIND_UNPARSED, f"имя `{node.id}` связывают РАЗНЫЕ рода: "
                f"{sorted(kinds)}", BLOCK_MIXED)
    if isinstance(node, ast.Subscript):
        index = node.slice
        if not (isinstance(index, ast.Constant)
                and isinstance(index.value, int)):
            return (KIND_UNPARSED,
                    "значение взято индексом, который прибор не разрешает",
                    BLOCK_INDEX)
        if depth >= max_hops:
            return (KIND_UNPARSED, _hop_why("значение, взятое индексом",
                                            max_hops), BLOCK_HOP)
        return _element_kind(node.value, index.value, funcs, depth, names,
                             max_hops)
    if isinstance(node, (ast.Attribute, ast.Starred)):
        return (KIND_UNPARSED,
                f"значение связано именем ({type(node).__name__})", BLOCK_FORM)
    return (KIND_UNPARSED, f"форма значения не разобрана ({type(node).__name__})",
            BLOCK_FORM)


def _hop_why(what: str, max_hops: int) -> str:
    """Причина отказа по пределу хопа, НАЗЫВАЮЩАЯ сам предел.

    Предел — вход, поэтому прозой он не называется: редакция «за вторым хопом»
    лгала бы при любом другом `--max-hops`, а читателю нужен тот предел, о
    который замер действительно уперся.
    """
    return (f"{what} за {max_hops + 1}-м хопом — глубже прибор не ходит "
            f"(предел входа --max-hops={max_hops})")


def _inner_why(seen: list[tuple[str, str, str | None]]) -> str:
    """Причины неразобранных ветвей, как их назвала САМАЯ ГЛУБОКАЯ дверь.

    Внешняя строка вида «возвраты `f()` не разобраны» отвечает на вопрос ГДЕ и
    молчит о том ПОЧЕМУ: читателю отчёта она не говорит ничего, а поле `block`
    отвечает машине. Половина названного долга есть тот же дефект, что у рода
    остатка в ADR-1305, — поэтому внешняя причина НЕСЁТ внутреннюю.
    """
    inner = sorted({why for kind, why, _b in seen if kind == KIND_UNPARSED})
    return " · ".join(inner) if inner else "причина НЕ НАЗВАНА"


def _deepest_block(seen: list[tuple[str, str, str | None]]) -> str:
    """ПРИЧИНА самой глубокой блокировки среди разобранных ветвей.

    Склеить её с причиной внешнего узла нельзя: внешним узлом тут всегда
    является зов или имя, и ярлык «дверь не в этом модуле» встал бы на ключ,
    который на деле упёрся в ПРЕДЕЛ ХОПА двумя уровнями ниже. Предпочтение —
    пределу хопа: именно он отвечает на вопрос «что прячет предел», ради
    которого поле и заведено.
    """
    blocks = [b for kind, _why, b in seen if kind == KIND_UNPARSED and b]
    if not blocks:
        return BLOCK_FORM
    if BLOCK_HOP in blocks:
        return BLOCK_HOP
    return blocks[0]


def _scoped_nodes(tree: ast.Module) -> list[tuple[ast.AST, dict]]:
    """Узлы дерева вместе с картой имён ИХ области (один хоп разрешения).

    Область выбирается ближайшей объемлющей функцией; имена модуля видны всем.
    Без привязки к области имя разрешалось бы чужим присваиванием, и род
    значения стал бы утверждением о ДРУГОМ объекте.
    """
    module_names = _name_bindings(tree)
    out: list[tuple[ast.AST, dict]] = []

    def visit(node: ast.AST, names: dict) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names = {**names, **_name_bindings(node)}
        out.append((node, names))
        for child in ast.iter_child_nodes(node):
            visit(child, names)

    visit(tree, module_names)
    return out


def producer_sites(tree: ast.Module, rel: str,
                   max_hops: int = DEFAULT_MAX_HOPS) -> list[dict]:
    """Места, где файл КЛАДЁТ ключ: словарный литерал либо присваивание индексу."""
    funcs = _module_functions(tree)
    out: list[dict] = []
    for node, names in _scoped_nodes(tree):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                name = _literal_key(key) if key is not None else None
                if name is None:
                    continue
                kind, why, block = value_kind(value, funcs, names=names,
                                              max_hops=max_hops)
                out.append({"file": rel, "line": getattr(key, "lineno", 0),
                            "key": name, "kind": kind, "why": why,
                            "block": block, "form": "словарный литерал"})
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if not isinstance(target, ast.Subscript):
                    continue
                name = _literal_key(target.slice)
                if name is None:
                    continue
                kind, why, block = value_kind(node.value, funcs, names=names,
                                              max_hops=max_hops)
                out.append({"file": rel, "line": target.lineno, "key": name,
                            "kind": kind, "why": why, "block": block,
                            "form": "присваивание индексу"})
    return out


def reader_sites(tree: ast.Module, rel: str) -> list[dict]:
    """Места, где файл СПРАШИВАЕТ ключ. Сила чтения — часть наблюдения."""
    # Ключ словарного литерала элементом списка/кортежа/множества не бывает по
    # построению грамматики, поэтому отдельного отсева «это КЛАДУТ, а не
    # спрашивают» слабому чтению не нужно; сильному он нужен — присваивание
    # индексу (`doc["ключ"] = …`) есть производство, а не чтение.
    assigned = {id(t.slice) for node in ast.walk(tree)
                if isinstance(node, ast.Assign)
                for t in node.targets if isinstance(t, ast.Subscript)}
    out: list[dict] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript):
            name = _literal_key(node.slice)
            if name is not None and id(node.slice) not in assigned:
                out.append({"file": rel, "line": node.lineno, "key": name,
                            "strength": "сильное", "form": 'doc["ключ"]'})
        elif isinstance(node, ast.Call):
            for arg in list(node.args) + [kw.value for kw in node.keywords]:
                name = _literal_key(arg)
                if name is not None:
                    out.append({"file": rel, "line": node.lineno, "key": name,
                                "strength": "сильное",
                                "form": "литерал ключа аргументом зова"})
        elif isinstance(node, (ast.List, ast.Set, ast.Tuple)):
            for elt in node.elts:
                name = _literal_key(elt)
                if name is not None:
                    out.append({"file": rel, "line": getattr(elt, "lineno", 0),
                                "key": name, "strength": "слабое",
                                "form": "литерал ключа в перечне"})
    return out


def _iter_python(roots: list[pathlib.Path]) -> list[pathlib.Path]:
    seen: dict = {}
    for root in roots:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.py")):
            seen.setdefault(path.resolve(), path)
    return list(seen.values())


def measure(repo_root: pathlib.Path, roots: list[pathlib.Path],
            surface_source: str,
            max_hops: int = DEFAULT_MAX_HOPS) -> dict:
    """Перепись. Ничего не чинит и ничего не пишет.

    `max_hops` — ВХОД, а не константа меры: он уезжает в отчёт, чтобы читатель
    знал, о каком пределе ему ответили (урок ADR-1219 про охват).
    """
    producers: dict = {}
    readers: dict = {}
    unparsed: list = []
    files_seen = 0
    files_parsed = 0
    for path in _iter_python(roots):
        files_seen += 1
        try:
            rel = str(path.relative_to(repo_root))
        except ValueError:
            rel = str(path)
        rel = rel.replace("\\", "/")
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            unparsed.append({"file": rel, "why": f"{type(exc).__name__}: {exc}"})
            continue
        files_parsed += 1
        for site in producer_sites(tree, rel, max_hops):
            producers.setdefault(site["key"], []).append(site)
        for site in reader_sites(tree, rel):
            readers.setdefault(site["key"], []).append(site)

    rows: list = []
    for key in sorted(set(producers) | set(readers)):
        puts = producers.get(key, [])
        real = [p for p in puts if not is_test_path(p["file"])]
        asks = readers.get(key, [])
        row = {
            "key": key,
            "producers": [f"{p['file']}:{p['line']}" for p in real],
            "scene_producers": [f"{p['file']}:{p['line']}"
                                for p in puts if is_test_path(p["file"])],
            "readers_strong": [], "readers_weak": [],
        }
        if not real:
            # Ключ без боевого производителя бывает ДВУХ родов, и склеить их
            # нельзя. Кладут только сцены ИЛИ спрашивают только тесты — это
            # словарь СЦЕН, предметом он не является. Спрашивает хоть один
            # боевой файл — это «читают то, чего никто не кладёт», и ответа о
            # нём у меры нет: НЕ ИЗМЕРЕНО с названной причиной.
            # Замер 19.12: без этого различения собственная батарея прибора
            # добавляла в ВЕРХНИЙ край вилки два своих же ключа (49 против 47),
            # то есть мера платила за свой словарь.
            scene_only = puts or (asks and all(is_test_path(a["file"])
                                               for a in asks))
            rows.append({**row, "kind": "—" if scene_only else KIND_UNPARSED,
                         "kind_why": ("боевого производителя нет: ключ живёт "
                                      "в сценах" if scene_only
                                      else "ключ только читают"),
                         "block": None if scene_only else BLOCK_NO_PRODUCER,
                         "verdict": VERDICT_SCENE_ONLY if scene_only
                         else VERDICT_UNMEASURED,
                         "why": ("производителя вне тестов нет, и спрашивают "
                                 "ключ только тесты — предметом не является и "
                                 "НАЗВАН" if scene_only else
                                 "ключ спрашивает боевой файл, а кто кладёт — "
                                 "не найдено")})
            continue
        producer_files = {p["file"] for p in real}
        strong = [a for a in asks if a["strength"] == "сильное"
                  and a["file"] not in producer_files]
        weak = [a for a in asks if a["strength"] == "слабое"
                and a["file"] not in producer_files]
        row["readers_strong"] = [f"{a['file']}:{a['line']}" for a in strong]
        row["readers_weak"] = [f"{a['file']}:{a['line']}" for a in weak]
        kinds = {p["kind"] for p in real}
        block = None
        if KIND_VERDICT in kinds and len(kinds) == 1:
            kind, kind_why = KIND_VERDICT, real[0]["why"]
        elif KIND_UNPARSED in kinds:
            kind = KIND_UNPARSED
            kind_why = "; ".join(sorted({p["why"] for p in real
                                         if p["kind"] == KIND_UNPARSED}))
            # Причина берётся у САМОГО производителя, а не выводится из текста:
            # у ключа с несколькими производителями блокировки бывают РАЗНЫЕ,
            # и предпочтение — пределу хопа, ради которого поле заведено.
            block = _deepest_block([(p["kind"], p["why"], p.get("block"))
                                    for p in real])
        elif len(kinds) == 1:
            kind, kind_why = kinds.pop(), real[0]["why"]
        else:
            kind = KIND_UNPARSED
            kind_why = f"производители кладут РАЗНЫЕ рода: {sorted(kinds)}"
            block = BLOCK_MIXED
        row["kind"], row["kind_why"], row["block"] = kind, kind_why, block
        if kind == KIND_UNPARSED:
            row["verdict"], row["why"] = VERDICT_UNMEASURED, kind_why
        elif kind != KIND_VERDICT:
            row["verdict"], row["why"] = VERDICT_NOT_A_VERDICT, kind_why
        elif strong:
            row["verdict"], row["why"] = VERDICT_READ, (
                f"сильных чтений {len(strong)}")
        elif weak:
            row["verdict"], row["why"] = VERDICT_MENTIONED, (
                f"слабых чтений {len(weak)}, сильных НИ ОДНОГО")
        else:
            row["verdict"], row["why"] = VERDICT_SUBJECT, (
                "вердикт оси объявлен и не спрошен НИ ОДНИМ файлом, кроме "
                "производителя")
        rows.append(row)

    return {
        "repo_root": str(repo_root), "surface_source": surface_source,
        "surface_roots": [str(r) for r in roots],
        "max_hops": max_hops,
        "files_seen": files_seen, "files_parsed": files_parsed,
        "rows": rows, "unparsed": unparsed,
    }


def known_member_state(census: dict) -> list[dict]:
    """Состояние КАЖДОГО известного члена. Потеря из поверхности = отказ."""
    rows = {row["key"]: row for row in observed(census, "rows", kind=list) or []}
    out: list = []
    for key, adr in sorted(KNOWN_MEMBERS.items()):
        row = rows.get(key)
        if row is None:
            out.append({"key": key, "adr": adr, "state": VERDICT_UNMEASURED,
                        "why": "ключа НЕТ в поверхности прибора"})
        else:
            out.append({"key": key, "adr": adr, "state": "в поверхности",
                        "why": f"{row['verdict']} — {row['why']}"})
    return out


def _count(rows: list, verdict: str) -> int:
    return sum(1 for row in rows if row["verdict"] == verdict)


def blocked_counts(census: dict) -> list[tuple[str, int]]:
    """Сколько ключей «НЕ ИЗМЕРЕНО» по КАЖДОЙ причине. Дверь ОДНА.

    Читатель (отчёт, `--json`, проба) спрашивает ЕЁ, а не считает сам: своя
    копия счёта разошлась бы с полем, и число «упирается в предел хопа» стало
    бы вторым местом правды. Порядок — по убыванию, ярлыки из `BLOCKS`.
    Строка без поля `block` идёт отдельным ярлыком, а не молчит: пропажа поля
    есть третий исход, а не ноль (инв. #17).
    """
    rows = observed(census, "rows", kind=list) or []
    tally: dict = {}
    for row in rows:
        if row["verdict"] != VERDICT_UNMEASURED:
            continue
        label = row.get("block") or "причина НЕ НАЗВАНА"
        tally[label] = tally.get(label, 0) + 1
    return sorted(tally.items(), key=lambda kv: (-kv[1], kv[0]))


def report(census: dict) -> list[str]:
    """Строки отчёта. Числа РАЗНОГО рода в одно не складываются."""
    rows = observed(census, "rows", kind=list) or []
    unparsed = observed(census, "unparsed", kind=list) or []
    subject = _count(rows, VERDICT_SUBJECT)
    mentioned = _count(rows, VERDICT_MENTIONED)
    unmeasured = _count(rows, VERDICT_UNMEASURED)
    out = [
        f"охват: {census.get('surface_source')} "
        f"(файлов {census.get('files_seen')}, разобрано "
        f"{census.get('files_parsed')})",
        f"дерево: {census.get('repo_root')}  (ВЫБОР НАПЕЧАТАН, не угадан)",
        f"предел хопа: --max-hops={census.get('max_hops')} "
        f"(ВХОД, не константа; замер насыщения — ADR-1319, перемерен ADR-1321)",
        "ВЕРДИКТ ОСИ, ОБЪЯВЛЕННЫЙ И НЕ ПРОЧИТАННЫЙ НИКЕМ — класс ADR-1313",
        f"  ключей в поверхности: {len(rows)}",
        f"  🚨 ПРЕДМЕТ (вердикт объявлен, читателя НЕТ): {subject}",
        f"  ◻️ упомянут, но не спрошен (слабое чтение есть, сильного нет): "
        f"{mentioned}",
        f"  ✅ читается: {_count(rows, VERDICT_READ)}",
        f"  ▫️ не вердикт (коллекция · словарь · число · вызываемое): "
        f"{_count(rows, VERDICT_NOT_A_VERDICT)}",
        f"  ▫️ кладут только сцены: {_count(rows, VERDICT_SCENE_ONLY)}",
        f"  НЕ ИЗМЕРЕНО: {unmeasured} ключ(а/ей) + {len(unparsed)} файл(ов)",
        f"  ВИЛКА населения предмета: {subject} … "
        f"{subject + mentioned + unmeasured}",
    ]
    # «Не разобрано» бывает РАЗНЫХ причин, и складывать их в одно число значит
    # терять ровно тот вопрос, ради которого предел стал входом: заказ G1271
    # п. 5 утверждал «все 17 упираются в предел хопа», а поле отвечает ПЯТЬ.
    by_block = blocked_counts(census)
    if by_block:
        out.append("  из них по ПРИЧИНЕ (поле `block`, не проза): "
                   + " · ".join(f"{name} {count}"
                                for name, count in by_block))
    for member in known_member_state(census):
        out.append(f"  известный член {member['adr']}: `{member['key']}` — "
                   f"{member['state']} ({member['why']})")
    for row in rows:
        if row["verdict"] == VERDICT_SUBJECT:
            out.append(f"  🚨 ПРЕДМЕТ  `{row['key']}` — кладёт "
                       f"{', '.join(row['producers'])}; род {row['kind']} "
                       f"({row['kind_why']}); чтений НИ ОДНОГО")
    for row in rows:
        if row["verdict"] == VERDICT_MENTIONED:
            out.append(f"  ◻️ УПОМЯНУТ  `{row['key']}` — кладёт "
                       f"{', '.join(row['producers'])}; слабые чтения: "
                       f"{', '.join(row['readers_weak'])}")
    for row in rows:
        if row["verdict"] == VERDICT_UNMEASURED:
            out.append(f"  НЕ ИЗМЕРЕНО  [{row.get('block') or 'причина НЕ НАЗВАНА'}]"
                       f"  `{row['key']}` — {row['why']}")
    for item in unparsed:
        out.append(f"  НЕ ИЗМЕРЕНО: {item['file']} — {item['why']}")
    out.append("— прибор только ЧИТАЕТ: ни карточек (инв. #14), ни data/, "
               "ни risk-логики, ни одной базы —")
    return out


def verdict_code(census: dict) -> tuple[int, str]:
    """Код возврата и его причина. Три исхода различимы (инв. #17)."""
    if observed(census, "files_seen", kind=int) in (None, 0):
        return 2, ("НЕ ИЗМЕРЕНО: в охвате нет ни одного файла — пустая "
                   "поверхность не есть ЗАМЕР нуля")
    for member in known_member_state(census):
        if member["state"] == VERDICT_UNMEASURED:
            return 2, (f"ИЗВЕСТНЫЙ ЧЛЕН класса потерян ({member['adr']} "
                       f"`{member['key']}`: {member['why']}) — число предмета "
                       "есть ответ о поверхности, которой мера не видела")
    rows = observed(census, "rows", kind=list) or []
    unparsed = observed(census, "unparsed", kind=list) or []
    if _count(rows, VERDICT_SUBJECT):
        return 1, "предмет НАЗВАН поимённо"
    if unparsed:
        return 2, f"НЕ ИЗМЕРЕНО: не разобрано файлов {len(unparsed)}"
    if _count(rows, VERDICT_MENTIONED) or _count(rows, VERDICT_UNMEASURED):
        return 1, ("предмета нет, но ВЕРХНИЙ край вилки не ноль — "
                   "упомянутое и неизмеренное названы")
    return 0, "ЗАМЕР нуля: предмета нет и неизмеренного нет"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repo-root", default=str(_HERE.parent),
                        help="дерево, о котором отвечаем (умолчание ПЕЧАТАЕТСЯ)")
    parser.add_argument("--surface-root", action="append", default=None,
                        help="охват: каталог с *.py; можно назвать несколько")
    parser.add_argument("--max-hops", type=int, default=DEFAULT_MAX_HOPS,
                        help=("предел разрешения рода в хопах (умолчание "
                              f"{DEFAULT_MAX_HOPS}, ПЕЧАТАЕТСЯ); 0 — ни "
                              "одного хопа"))
    parser.add_argument("--json", action="store_true",
                        help="машинный отчёт вместо строк")
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(args.repo_root).resolve()
    if args.surface_root:
        roots = [pathlib.Path(r).resolve() for r in args.surface_root]
        source = "названо входом --surface-root"
    else:
        roots = [repo_root / part for part in DEFAULT_SURFACE]
        source = "умолчание: " + " · ".join(DEFAULT_SURFACE)

    if args.max_hops < 0:
        print("НЕ ИЗМЕРЕНО: --max-hops отрицателен — предел хопа не есть "
              "отрицательное число", file=sys.stderr)
        return 2
    census = measure(repo_root, roots, source, args.max_hops)
    code, why = verdict_code(census)
    if args.json:
        print(json.dumps({**census, "code": code, "code_why": why},
                         ensure_ascii=False, indent=2, default=str))
    else:
        for line in report(census):
            print(line)
        print(f"  вердикт: {why} (код {code})")
    return code


if __name__ == "__main__":  # pragma: no cover - CLI
    raise SystemExit(main())
