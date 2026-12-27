#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ДВЕРЬ ДОСТАВКИ ПЛАТИТ ОБХОДОМ ДЕРЕВА, А НЕ УЕЗЖАЮЩИМИ БАЙТАМИ.

ЗАЧЕМ. Семейство дверей доставки растёт (`.claude/rules/deployment.md` —
двадцать одна дверь), и цена каждого пуша есть СУММА их цен. Сосед
`scripts/origin_tip_read_census.py` (ADR-1336) закрыл ОДИН род этой цены —
порождение `git` на КАЖДУЮ страницу — и предмет того класса исчерпан (замер
#1520: 1 → 0). Но замер ТОГО ЖЕ цикла сказал вслух и вторую половину: на тех же
страницах секундомер ВСЕЙ двери показал **2,468 → 2,613 с**, то есть выигрыш
git-части вердикта о ЦЕНЕ не дал. Доминирует другое — **сборка словаря «кто
производит значение» (24 614 имён) и разбор страниц**, то есть ОБХОД ДЕРЕВА.

ДОЛГ, ради которого прибор написан (заказ G1288 п. 7, ПЕРВЫЙ кандидат, дословно):
«дверь платит СБОРКОЙ СЛОВАРЯ, а не чтением вершины — доминанта цены ИЗМЕРЕНА
(24 614 имён на КАЖДОМ зове гейта), прибора у класса нет, население НЕ ИЗМЕРЕНО».

ЧЕМ ЭТОТ ВОПРОС ОТЛИЧАЕТСЯ ОТ СОСЕДСКОГО. Сосед считает ПОРОЖДЕНИЯ ПРОЦЕССА и
отвечает «сколько раз дверь спросила вершину». Здесь считаются ОТКРЫТИЯ ФАЙЛОВ
и спрашивается ДРУГОЕ: **сколько файлов, которых в наборе НЕТ, дверь прочла,
чтобы судить набор.** Дверь, не породившая ни одного процесса, этой мерой может
оказаться самой дорогой в семействе — ровно это и вышло у семнадцатой оси.

ПОЧЕМУ МЕРКА ЭМПИРИЧЕСКАЯ, А НЕ ПО ФОРМЕ КОДА. «В теле есть `rglob`» ошибается в
ОБЕ стороны: обход бывает за ХОПОМ у помощника (дословно граница, о которую
спотыкались сторож претензии ``injected-clock`` ADR-897 и перепись ADR-1073), а
`rglob` в теле бывает по каталогу самого набора. Поэтому дверь ЗОВЁТСЯ, а
открытия СЧИТАЮТСЯ у настоящей двери к ОС.

ДВЕРЬ СЧЁТА ОДНА, И ЭТО ИЗМЕРЕНО, А НЕ ОБЪЯВЛЕНО. ``io.open`` и
``builtins.open`` — ОДИН И ТОТ ЖЕ объект, достижимый ДВУМЯ ИМЕНАМИ (замер
22.12: ``io.open is builtins.open`` → ``True``; ``Path.open`` зовёт именно
``io.open``, поэтому подмена одного ``builtins`` чтения через ``Path`` НЕ ЛОВИТ).
Подменяются ОБА имени ОДНОЙ обёрткой, зовущей ПОДЛИННИК, — тогда настоящее
открытие считается РОВНО ОДИН РАЗ. Это обратная сторона урока
``run``/``Popen``: там две «двери» оказались одной, посчитанной дважды; здесь
одна дверь достижима двумя именами, и подменить надо оба, чтобы не считать
половину. Вопрос «нет ли у модуля ВТОРОЙ двери чтения» (``os.open``, ``os.read``,
``mmap``, ``codecs.open``) задаётся ОТДЕЛЬНО и ДО счёта, по AST, и находка там
обращает весь замер в **НЕ ИЗМЕРЕНО**: счёт был бы НИЖНЕЙ ГРАНИЦЕЙ под видом
счёта (инв. #17).

ЦЕНА РАЗЛАГАЕТСЯ НА ДВЕ ЧАСТИ, И КЛАССУ ПРИНАДЛЕЖИТ ОДНА. Два замера задают
прямую «чтения = наклон · страницы + постоянная». Наклон есть цена ДОСТАВКИ, и
он классу не принадлежит; предмет — ПОСТОЯННАЯ, то есть цена, которой набор НЕ
ОБЪЯСНЯЕТ. Мерка «прирост против прироста» была первой редакцией и покраснела
на собственной батарее: дверь, читающая дерево И по файлу на страницу, под ней
выходила «пропорциональной» — предмет в пять тысяч чтений исчезал молча.

ПОРОГ — ВХОД, А ЕГО УМОЛЧАНИЕ ВЫЧИСЛЯЕТСЯ ИЗ НАБОРА, а не набрано числом:
предмет — дверь, чья ПОСТОЯННАЯ часть больше, чем файлов в наборе. Это
не вкусовая граница, а само утверждение класса: цена, которую набор НЕ
ОБЪЯСНЯЕТ. Набранная константа была бы ошибкой ADR-1219 с другой стороны —
вопрос «а при другом пороге?» стал бы незадаваем.

РОДЫ (их ШЕСТЬ, и `fixed_small` в предмет не схлопывается):

===========================  ====================================================
род                          когда
===========================  ====================================================
``tree_index``               ПОСТОЯННАЯ часть чтений вне набора ≥ порога —
                             **ПРЕДМЕТ**
``fixed_small``              постоянная часть ЕСТЬ, но порога не достигла
                             (названный род, НЕ находка)
``payload_scaled``           постоянной части нет — цену объясняет доставка,
                             а не дерево
``payload_only``             открыт только набор — ЗАМЕР
``no_file_read``             не открыто НИ ОДНОГО файла — **ЗАМЕР НУЛЯ** на этой
                             нагрузке (слепок ADR-774 отдаёт байты из памяти,
                             поэтому это штатный чистый род, а не немота)
``unmeasured``               дверь подняла исключение · вторая дверь чтения у
                             модуля · дифференциал не снят · набор < 2 страниц
===========================  ====================================================

ОСЕЙ ДВЕ, И ВТОРАЯ НЕ СХЛОПЫВАЕТСЯ В ПЕРВУЮ (ADR-1338). Чтения и ОБХОДЫ
КАТАЛОГОВ меряются РАЗНЫМИ единицами, поэтому складывать их нельзя — а молчать
о второй значило бы выдавать «не открыл ни файла» за «ничего не стои́т». У
КАЖДОЙ двери поэтому ДВА рода: род оси ЧТЕНИЯ (таблица выше, ключ ``kind``) и
род оси ОБХОДА (ключ ``walk_kind``), и предмет прибора есть ОБЪЕДИНЕНИЕ:

===========================  ====================================================
род оси обхода               когда
===========================  ====================================================
``tree_walk``                ПОСТОЯННАЯ часть ОБХОДОВ ≥ порога — **ПРЕДМЕТ**
``walk_small``               постоянная часть обходов есть, но порога не достигла
``walk_scaled``              постоянной части нет — обход объясняет доставка
``no_walk``                  не обойдено НИ ОДНОГО каталога — **ЗАМЕР НУЛЯ**
``unmeasured``               дифференциал обходов НЕ СНЯТ либо дверь не измерена
===========================  ====================================================

ДИФФЕРЕНЦИАЛ СНИМАЕТСЯ ВТОРЫМ ПРОЦЕССОМ, И ЭТО НЕ КАПРИЗ. Слепок байтов
(ADR-774) ПЕРЕСЪЁМКЕ НЕ ПОДЛЕЖИТ — второй пин стёр бы наблюдение, ради которого
пин берётся. Значит вторая нагрузка требует второго процесса; обойти инвариант
подменой его флага значило бы чинить прибор ценой предмета, который прибор же
охраняет. Порядок дверей в обоих прогонах ОДИН И ТОТ ЖЕ: ввоз модуля читает
файлы РОВНО ОДИН раз за процесс (кэш ``sys.modules``), и сравнение прогонов с
разным порядком было бы о КЭШЕ, а не о цене. Сама половина — **ВЫБОРКА ЧЕРЕЗ
ОДИН, сохраняющая РОД файлов**, а не ПРЕФИКС: префикс теряет род, лежащий в
хвосте, дверь на такой половине КОРОТКОЗАМЫКАЕТСЯ, и рост «0 → N» читается
пропорциональным — то есть находка превращается в чистое. Это ИЗМЕРЕНО на живом
наборе 22.12, не предположено (``half_payload``).

ЧЕГО ПРИБОР НЕ ЗАКРЫВАЕТ. Обход считается ОДНОЙ дверью ``os.scandir``, и этого
довольно ровно потому, что ``os.walk``/``Path.rglob``/``os.listdir`` зовут
ИМЕННО ЕЁ, — но обход, выполненный ДРУГИМ именем (`glob.glob` через `os.fwalk`,
обход в расширении), прибору не виден, и нулём это не считается. Счёт обходов
есть счёт ЗОВОВ, а не каталогов: один зов отдаёт итератор любой длины, поэтому
ось обхода отвечает «сколько раз дверь спросила каталог», а не «сколько имён
прочла». Чтение, выполненное ДОЧЕРНИМ процессом (`git`), этой дверью не видно
вовсе — это предмет соседа ADR-1336. Вопрос о второй двери чтения задаётся
МОДУЛЮ ДОСТАВКИ, и дверь, спрятанная у помощника ЗА ХОПОМ, прибору не видна:
та же граница одного хопа. Охват (модуль доставки) и нагрузка — ВХОДЫ, и ВЫБОР
ПЕЧАТАЕТСЯ. Прибор только ЧИТАЕТ: карточек не двигает (инв. #14), ни
risk-логики, ни ``data/``, ни одного пуша.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import contextlib
import glob as _glob
import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path

#: Сосед по семейству. Перечень дверей и сбор нагрузки берутся У НЕГО, своей
#: копии нет НИ ОДНОЙ: разойдись перечни — два прибора отвечали бы о РАЗНЫХ
#: множествах дверей под одним словом «семейство» (урок ADR-1073 о двух копиях
#: разбора). Храповик этого свойства — `test_tree_index_cost_census.py`.
NEIGHBOUR_PROBER = "origin_tip_read_census.py"

#: Единственная дверь чтения, которую прибор СЧИТАЕТ. Имён у неё ДВА, объект
#: ОДИН (`io.open is builtins.open` → True, замер 22.12).
COUNTED_READ_DOOR = "io.open ≡ builtins.open"

#: Двери чтения, наличие которых обращает замер в НЕ ИЗМЕРЕНО.
FOREIGN_READ_DOORS = frozenset({"fdopen", "mmap", "copyfile", "copy2"})

#: Двери чтения модуля `os`, сверх посчитанной.
FOREIGN_OS_READ_DOORS = frozenset({"open", "read", "pread", "sendfile"})

CLEAN_EXIT, FOUND_EXIT, UNMEASURED_EXIT = 0, 1, 2

#: Двери ОБХОДА каталога, которые прибор СЧИТАЕТ. Их НЕСКОЛЬКО, и одного
#: `os.scandir` не хватало: `Path.glob`/`Path.rglob` перечисляют каталоги через
#: `glob._StringGlobber.scandir` — встроенный `os.scandir`, ЗАХВАЧЕННЫЙ в
#: атрибут КЛАССА при импорте модуля `glob` (замер 27.12: `is` с `os.scandir`
#: → True). Подмена МОДУЛЬНОГО имени такой ссылки не достаёт, и замер 27.12
#: показал цену: `Path.glob` на 400 файлах — **0** зовов, `rglob` по
#: `spa_core/` на 5150 файлах — **0** вместо **286** каталогов. `os.listdir` —
#: второй СИСТЕМНЫЙ вызов перечисления; на 3.13 `Path.iterdir` идёт не через
#: него, но дверь от этого не перестаёт быть дверью.
#: Форма записи: (печатное имя · путь носителя · атрибут).
WALK_DOORS = (
    ("os.scandir", "os", "scandir"),
    ("os.listdir", "os", "listdir"),
    ("glob._StringGlobber.scandir", "glob._StringGlobber", "scandir"),
)


#: Единственная дверь ПОРОЖДЕНИЯ, которую прибор СЧИТАЕТ. Имён у неё много
#: (`subprocess.run`, `check_output`, `check_call`, `call`, `Popen`, да и
#: `os.popen`), а объект ОДИН: все они проходят через
#: `subprocess.Popen.__init__`. Это ЗАМЕР, а не рассуждение (27.12,
#: python 3.13.11): четыре РАЗНЫХ имени дали РОВНО четыре счёта. Считать
#: `run` И `Popen` значило бы посчитать ОДНО порождение ДВАЖДЫ — дословный
#: урок #1517, где все числа вышли вдвое.
#: Форма записи та же, что у двери обхода: (печатное имя · носитель · атрибут).
SPAWN_DOOR = ("subprocess.Popen.__init__", "subprocess.Popen", "__init__")

#: Двери порождения СВЕРХ посчитанной: они идут МИМО `Popen` (`os.system` —
#: C-овый `system()`, `os.posix_spawn`/`os.exec*`/`os.spawn*`/`os.fork` —
#: прямые системные вызовы). Вопрос об их наличии задаётся ОТДЕЛЬНО и ДО
#: счёта: рабочий счёт по одной двери ничего не говорит о том, не порождает ли
#: модуль процессы ДРУГОЙ (дословный урок `pyflakes`).
#: ⚠️ `os.popen` сюда НЕ входит, и это ЗАМЕР: в CPython он реализован ЧЕРЕЗ
#: `Popen` и посчитан. Объявить его чужим значило бы покраснеть на ВЕРНОМ
#: состоянии — та же ошибка, что порог «предмета нет» у ADR-1073.
FOREIGN_SPAWN_DOORS = frozenset({
    "system", "posix_spawn", "posix_spawnp", "execv", "execve", "execvp",
    "execl", "execlp", "spawnv", "spawnve", "spawnvp", "spawnl", "spawnlp",
    "fork", "forkpty",
})

#: Зовы `git`, которыми ЧУЖОЙ ПРОЦЕСС ПЕРЕЧИСЛЯЕТ: один такой зов проходит
#: дерево вершины либо список ссылок ЦЕЛИКОМ, и страницами набора эта цена не
#: объясняется вовсе. Перечень — ОБЪЯВЛЕНИЕ, и он ПЕЧАТАЕТСЯ.
ENUMERATING_GIT = frozenset({
    "ls-tree", "ls-files", "ls-remote", "archive", "for-each-ref",
    "rev-list", "log", "grep", "diff-tree", "diff", "status", "show-ref",
})

#: Зовы `git` о ТОЧЕЧНОМ предмете — об одном объекте, ссылке или настройке.
#: Перечислением они НЕ являются, и свести их с предыдущими значило бы
#: объявить предметом КАЖДУЮ дверь, спросившую вершину о её же существовании
#: (дословная находка `cat-file -e` у соседа-прибора, ADR-1339).
POINT_GIT = frozenset({
    "cat-file", "rev-parse", "merge-base", "show", "hash-object",
    "symbolic-ref", "config", "var", "check-ignore", "update-ref",
})


#: Корни, от которых разрешается путь носителя ОБЪЯВЛЕННОЙ двери — и обхода,
#: и порождения. Словарь ОДИН на оба семейства нарочно: разбор пути носителя
#: есть ОДИН вопрос, и вторая копия разрешителя означала бы, что две оси
#: ищут носителя РАЗНЫМИ правилами под одним словом «объявленная дверь».
#: Отдельным словарём — чтобы батарея могла подать СВОЙ носитель и проверить
#: возврат унаследованного атрибута, не трогая ни `os`, ни `glob`, ни
#: `subprocess`.
_DOOR_HOLDERS = {"os": os, "glob": _glob, "subprocess": subprocess}


def _door_holder(dotted: str):
    """Путь носителя ОБЪЯВЛЕННОЙ двери → объект-носитель либо ``None``.

    Носитель ищется ОТ ВВЕЗЁННОГО модуля, а не `eval`-ом: имя приватного класса
    есть подробность версии интерпретатора, и «не нашли» обязано быть исходом,
    а не исключением.
    """
    head, *rest = dotted.split(".")
    holder = _DOOR_HOLDERS.get(head)
    for step in rest:
        if holder is None:
            return None
        holder = getattr(holder, step, None)
    return holder


def install_walk_counters(bump) -> tuple:
    """Подменить КАЖДУЮ объявленную дверь обхода → ``(вернуть, имена, пропажи)``.

    ``bump(имя)`` зовётся на КАЖДОМ перечислении каталога; возвращаются
    восстановитель, перечень ПОСЧИТАННЫХ дверей и перечень НЕ НАЙДЕННЫХ.

    **«Умеет ли прибор посчитать» — ОТДЕЛЬНЫЙ вопрос, и он задаётся ДО счёта**
    (дословный урок `pyflakes`, `.claude/rules/deployment.md` § про pid):
    рабочий счёт по одной двери ничего не говорит о том, не перечисляет ли
    модуль каталоги ДРУГОЙ. Пропажа — третий исход (инв. #17), а не ноль:
    счёт при ней был бы НИЖНЕЙ ГРАНИЦЕЙ под видом счёта, и ошибка шла бы в
    сторону «чисто».

    Двойного счёта нет, и это ЗАМЕР, а не рассуждение (27.12, python 3.13.11):
    `Path.iterdir` → `os.scandir` ×1 · `Path.glob` → глоббер ×1 и `os.scandir`
    ×0 · `os.walk` → `os.scandir` ×1 на каталог. Делегируй глоббер в
    модульное имя — и одно перечисление считалось бы ДВАЖДЫ (урок `run`/`Popen`,
    #1517); положительный контроль на это стои́т в батарее.
    """
    saved, named, missing = [], [], []
    for name, dotted, attr in WALK_DOORS:
        holder = _door_holder(dotted)
        if holder is None or not hasattr(holder, attr):
            missing.append(f"{name} (носителя `{dotted}` или атрибута нет)")
            continue
        own = attr in getattr(holder, "__dict__", {})
        raw = holder.__dict__[attr] if own else None
        is_static = isinstance(raw, staticmethod)
        real = raw.__func__ if is_static else getattr(holder, attr)
        if not callable(real):
            missing.append(f"{name} (атрибут не вызываем: {type(real).__name__})")
            continue

        def _counting(_name=name, _real=real):
            def f(path=".", *a, **k):
                bump(_name)
                return _real(path, *a, **k)
            return f

        setattr(holder, attr, staticmethod(_counting()) if is_static
                else _counting())
        #: Возврат помнит, БЫЛ ли атрибут СВОИМ у носителя: унаследованный
        #: восстанавливается СНЯТИЕМ подмены, а не присваиванием подлинника —
        #: иначе носитель навсегда получил бы свою копию чужого атрибута.
        saved.append((holder, attr, raw, own))
        named.append(name)

    def restore():
        for holder, attr, original, own in reversed(saved):
            if own:
                setattr(holder, attr, original)
            else:
                with contextlib.suppress(AttributeError):
                    delattr(holder, attr)

    return restore, named, missing


def install_spawn_counter(bump) -> tuple:
    """Подменить ОБЪЯВЛЕННУЮ дверь порождения → ``(вернуть, имена, пропажи)``.

    ``bump(argv)`` зовётся на КАЖДОМ порождении дочернего процесса; возвращаются
    восстановитель, перечень ПОСЧИТАННЫХ дверей и перечень НЕ НАЙДЕННЫХ.

    **Дверь ОДНА, и это ЗАМЕР.** `subprocess.run`, `check_output`, `check_call`,
    `call`, прямой `Popen` и даже `os.popen` проходят через
    `subprocess.Popen.__init__`; подмена обоих концов посчитала бы ОДНО
    порождение ДВАЖДЫ (урок #1517, где от двойного счёта все числа вышли вдвое).
    Положительный контроль на это стои́т в батарее.

    **«Умеет ли прибор посчитать» — ОТДЕЛЬНЫЙ вопрос, и он задаётся ДО счёта**:
    пропажа двери есть ТРЕТИЙ исход (инв. #17), а не ноль, иначе счёт был бы
    НИЖНЕЙ ГРАНИЦЕЙ под видом счёта и ошибка шла бы в сторону «чисто».
    """
    name, dotted, attr = SPAWN_DOOR
    holder = _door_holder(dotted)
    if holder is None or not hasattr(holder, attr):
        return (lambda: None), [], [f"{name} (носителя `{dotted}` или атрибута нет)"]
    real = getattr(holder, attr)
    if not callable(real):
        return (lambda: None), [], [
            f"{name} (атрибут не вызываем: {type(real).__name__})"]

    def counting(self, *a, **k):
        #: argv берётся И из позиционного, И из именованного аргумента:
        #: `Popen(args=[...])` — законная форма, и мерка, смотрящая только на
        #: позицию, назвала бы такое порождение НЕ РАЗОБРАННЫМ. Половина
        #: наблюдения — та же бомба, что половина инъекции.
        bump(a[0] if a else k.get("args"))
        return real(self, *a, **k)

    setattr(holder, attr, counting)

    def restore():
        setattr(holder, attr, real)

    return restore, [name], []


def foreign_spawn_doors(src: str) -> set:
    """Двери порождения модуля СВЕРХ посчитанной → множество имён.

    Вопрос задаётся ПО AST и ОТДЕЛЬНО от счёта: исполнять уезжающие байты,
    чтобы узнать, что они про себя говорят, значило бы поверить им на слово.
    Охват — ОДИН ХОП (собственный текст модуля доставки), и это ГРАНИЦА, а не
    замер пустоты за ней: порождение из ввезённого помощника счёт поймает
    (дверь подменена у интерпретатора), а вот ЧУЖУЮ дверь в помощнике этот
    вопрос не увидит.
    """
    found = set()
    for node in ast.walk(ast.parse(src)):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if isinstance(fn, ast.Attribute) and fn.attr in FOREIGN_SPAWN_DOORS:
            base = fn.value
            if isinstance(base, ast.Name) and base.id in {"os", "pty"}:
                found.add(f"{base.id}.{fn.attr}")
    return found


def spawn_observe(args, git_subcommand) -> tuple:
    """Одно порождение → ``(род, ярлык)``. ЕДИНСТВЕННАЯ дверь рода порождения.

    ``git_subcommand`` — разбор подкоманды, ВВЕЗЁННЫЙ У СОСЕДА-прибора
    (`origin_tip_read_census._git_subcommand`). Своей копии здесь нет НИ ОДНОЙ
    и умолчания тоже: «какая это подкоманда» есть ОДИН вопрос, и вторая копия
    означала бы, что два прибора судят argv РАЗНЫМИ правилами под одним словом
    (урок ADR-1073 о двух копиях разбора, повторённый ADR-1339).

    Родов ТРИ, и третий в первые два НЕ схлопывается:

    * ``enum`` — объявленный зов `git`, ПЕРЕЧИСЛЯЮЩИЙ (``ls-tree``,
      ``ls-remote``, ``archive``…): один такой зов проходит дерево вершины или
      список ссылок ЦЕЛИКОМ;
    * ``point`` — объявленный зов `git` о ТОЧЕЧНОМ предмете (``cat-file -e``,
      ``rev-parse``): перечислением не является;
    * ``unparsed`` — **НЕ РАЗОБРАНО**: программа не `git` либо подкоманда не
      объявлена ни одним перечнем. Что делал чужой процесс, мера не знает, и
      выдать это за ``point`` значило бы объявить нулём неизмеренное (инв. #17);
      выдать за ``enum`` — выдумать находку.
    """
    try:
        items = [str(x) for x in (list(args) if not isinstance(args, (str, bytes))
                                  else [args])]
    except TypeError:
        return "unparsed", "argv не перечислим"
    if not items:
        return "unparsed", "пустой argv"
    program = Path(items[0]).name
    if program != "git":
        return "unparsed", f"программа `{program}` — не `git`"
    sub = git_subcommand(items)
    if sub in ENUMERATING_GIT:
        return "enum", f"git {sub}"
    if sub in POINT_GIT:
        return "point", f"git {sub}"
    return "unparsed", f"подкоманда `git {sub}` не объявлена ни одним перечнем"


def _neighbour(scripts_dir: Path):
    """Ввезти соседа-прибор → ``(модуль|None, причина)``.

    Ввоз ПО ПУТИ, а не по имени пакета: прибор зовут из любого дерева, и
    ``import`` по имени привёл бы к соседу ДРУГОГО дерева — ровно дефект
    ADR-796 («дерево, из которого читаются байты»), только для кода прибора.
    """
    path = scripts_dir / NEIGHBOUR_PROBER
    if not path.is_file():
        return None, (f"соседа-прибора {path} нет — перечень дверей и сбор "
                      f"нагрузки спросить НЕЧЕМ: НЕ ИЗМЕРЕНО")
    spec = importlib.util.spec_from_file_location("_ticc_neighbour", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except BaseException as exc:                                    # noqa: BLE001
        return None, (f"сосед-прибор не ввезён ({type(exc).__name__}: "
                      f"{str(exc)[:160]}) — НЕ ИЗМЕРЕНО")
    for attr in ("declared_doors", "collect_payload", "DEFAULT_PAYLOAD",
                 "DEFAULT_DELIVERY_MODULE", "door_argument",
                 "_git_subcommand"):
        if not hasattr(mod, attr):
            return None, (f"у соседа-прибора нет двери `{attr}` — перечень "
                          f"дверей разошёлся бы с ним: НЕ ИЗМЕРЕНО")
    return mod, ""


def foreign_read_doors(src: str) -> set:
    """Двери чтения модуля СВЕРХ посчитанной → множество имён.

    Вопрос задаётся ОТДЕЛЬНО от счёта и ДО него: рабочий счёт по одной двери
    ничего не говорит о том, не читает ли модуль файлы ДРУГОЙ — дословный урок
    ``pyflakes`` (`.claude/rules/deployment.md` § про pid).
    """
    found = set()
    for node in ast.walk(ast.parse(src)):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if isinstance(fn, ast.Attribute):
            base = fn.value
            if isinstance(base, ast.Name):
                if base.id == "os" and fn.attr in FOREIGN_OS_READ_DOORS:
                    found.add(f"os.{fn.attr}")
                elif base.id in {"mmap", "shutil"} and fn.attr in FOREIGN_READ_DOORS:
                    found.add(f"{base.id}.{fn.attr}")
                elif base.id == "codecs" and fn.attr == "open":
                    found.add("codecs.open")
    return found


def classify_open(path, payload_set) -> str:
    """Открытый путь → ``payload`` либо ``tree``. ЕДИНСТВЕННАЯ дверь разделения.

    Сравнение по РАЗРЕШЁННОМУ пути: дверь получает набор абсолютными путями, а
    читать его может через ``Path`` того же файла, пришедший другой дорогой.
    Нечитаемое имя (дескриптор, объект без пути) — ``tree``: ошибаться эта мерка
    обязана в сторону НАХОДКИ, иначе чтение, которого она не поняла, молча
    уменьшило бы предмет.
    """
    try:
        text = os.fspath(path)
    except TypeError:
        return "tree"
    if not isinstance(text, str):
        try:
            text = text.decode("utf-8", "replace")
        except Exception:                                           # noqa: BLE001
            return "tree"
    try:
        real = os.path.realpath(text)
    except OSError:
        real = text
    return "payload" if real in payload_set else "tree"


def fixed_component(tree_full: int, tree_half: int, pages_full: int,
                    pages_half: int) -> float:
    """ПОСТОЯННАЯ часть цены по двум замерам → число файлов.

    Две точки задают прямую ``чтения = наклон · страницы + постоянная``;
    предмет класса — именно ПОСТОЯННАЯ (пересечение), потому что она и есть
    цена, которой набор НЕ ОБЪЯСНЯЕТ. Наклон — цена доставки, и он классу не
    принадлежит.

    ⚠️ Первая редакция судила ПРИРОСТ против прироста набора, и её покраснила
    собственная батарея: дверь, читающая 5000 файлов дерева И по одному файлу
    на страницу, даёт прирост РОВНО как у набора — под той меркой она выходила
    «пропорциональной», то есть предмет в 5000 чтений исчезал молча.
    """
    span = pages_full - pages_half
    slope = (tree_full - tree_half) / span if span else 0.0
    return tree_full - slope * pages_full


def verdict_for(tree_full: int, tree_half, payload_reads: int, pages_full: int,
                pages_half, threshold: int, state: str, why: str) -> tuple:
    """Род двери по наблюдению → ``(род, причина)``. ЕДИНСТВЕННАЯ дверь рода.

    Порядок осей существен. Сперва отсеивается НЕ ИЗМЕРЕНО: дверь, поднявшая
    исключение, о цене не сказала ничего, и выдать её за ``no_file_read``
    значило бы объявить нулём неизмеренное (инв. #17). Затем ЗАМЕР НУЛЯ —
    он честный и частый: байты набора дверь берёт из слепка (ADR-774), то есть
    штатная дверь не открывает ни одного файла вовсе.

    Дальше судит ПОСТОЯННАЯ ЧАСТЬ цены (``fixed_component``), а не прирост и не
    строгое равенство: обе прежние мерки ошибались в сторону «чисто» — первая
    на двери «дерево плюс файл на страницу», вторая на двери, чей счёт между
    процессами гуляет на единицы.
    """
    if state != "ok":
        return "unmeasured", why
    if tree_full == 0:
        return ("payload_only" if payload_reads else "no_file_read"), ""
    if tree_half is None:
        return "unmeasured", ("дифференциал по набору НЕ СНЯТ — «цена от набора "
                              "НЕ зависит» и «растёт вместе с ним» НЕРАЗЛИЧИМЫ")
    fixed = fixed_component(tree_full, tree_half, pages_full, pages_half or 0)
    if fixed >= threshold:
        return "tree_index", ""
    if fixed >= 1:
        return "fixed_small", ""
    return "payload_scaled", ""


def walk_verdict_for(walks_full: int, walks_half, pages_full: int,
                     pages_half, threshold: int, state: str,
                     doors_missing: tuple | list = ()) -> tuple:
    """Род ОСИ ОБХОДА по наблюдению → ``(род, причина)``. ЕДИНСТВЕННАЯ дверь.

    Ось отвечает на вопрос, которого у прибора не было до ADR-1338: «сколько
    каталогов дверь перечислила, чтобы судить набор». До него обход считался и
    ПЕЧАТАЛСЯ, но в род НЕ ВХОДИЛ, и дверь, перечисляющая дерево и не
    открывающая ни файла, выходила ``no_file_read`` — род, который таблица
    прибора называет «штатный чистый род, а не немота». То есть НЕ ИЗМЕРЕННАЯ
    цена выдавалась за ЗАМЕР НУЛЯ (инв. #17), и ошибка шла в сторону «чисто».

    Порядок осей тот же, что у оси чтения, и по той же причине: сперва НЕ
    ИЗМЕРЕНО (дверь, поднявшая исключение, об обходе не сказала ничего), затем
    ЗАМЕР НУЛЯ, и только потом ПОСТОЯННАЯ ЧАСТЬ — не прирост и не строгое
    равенство. Порог берётся ТОТ ЖЕ, что у оси чтения: утверждение класса одно
    — «цена, которой набор НЕ ОБЪЯСНЯЕТ», — и второй порог был бы второй
    границей на одно утверждение.
    """
    if doors_missing:
        return "unmeasured", (
            f"объявленной двери обхода в этом интерпретаторе НЕТ "
            f"({'; '.join(doors_missing)}) — счёт был бы НИЖНЕЙ ГРАНИЦЕЙ под "
            f"видом счёта: НЕ ИЗМЕРЕНО")
    if state != "ok":
        return "unmeasured", ""
    if walks_full == 0:
        return "no_walk", ""
    if walks_half is None:
        return "unmeasured", ("дифференциал ОБХОДА НЕ СНЯТ — «обход от набора "
                              "НЕ зависит» и «растёт вместе с ним» НЕРАЗЛИЧИМЫ")
    fixed = fixed_component(walks_full, walks_half, pages_full, pages_half or 0)
    if fixed >= threshold:
        return "tree_walk", ""
    if fixed >= 1:
        return "walk_small", ""
    return "walk_scaled", ""


def spawn_verdict_for(enum_full: int, enum_half, unparsed: int,
                      pages_full: int, pages_half, min_enum: int, state: str,
                      doors_missing: tuple | list = (),
                      foreign: tuple | list = ()) -> tuple:
    """Род оси ПОРОЖДЕНИЯ по наблюдению → ``(род, причина)``. ЕДИНСТВЕННАЯ дверь.

    Ось отвечает на вопрос, которого у прибора не было до ADR-1343:
    **перечислял ли за дверь ЧУЖОЙ ПРОЦЕСС**. Ни одна дверь интерпретатора его
    не ловит по построению: `git ls-tree -r <sha>` проходит вершину целиком, не
    открыв в этом процессе ни файла и не позвав ни `os.scandir`, ни глоббера.
    До этой оси такая дверь выходила ``no_walk`` — род, который таблица прибора
    называет «штатный чистый род, а не немота», то есть НЕ ИЗМЕРЕННАЯ цена
    выдавалась за ЗАМЕР НУЛЯ (инв. #17), и ошибка шла в сторону «чисто».

    **Порог у этой оси СВОЙ, и это не вторая граница на одно утверждение, а
    другая ЕДИНИЦА.** Зов двери обхода перечисляет ОДИН каталог, поэтому у осей
    чтения и обхода порог совпадает с размером набора. Зов `git ls-tree -r`
    перечисляет ВСЮ вершину (замер 27.12: 28 011 путей достижимо от
    `origin/main`), то есть ОДИН такой зов уже несёт цену, которой набор не
    объясняет. Сравнивать его с «65 каталогов» значило бы складывать разные
    единицы — ровно то, против чего предупреждает итог отчёта. Порог ВХОД
    (`--spawn-min`), умолчание **1**, и ВЫБОР ПЕЧАТАЕТСЯ.

    Порядок осей тот же, что у двух соседних, и по той же причине: сперва
    отсеивается НЕ ИЗМЕРЕНО (пропавшая дверь счёта · чужая дверь порождения ·
    поднятое исключение · НЕ РАЗОБРАННОЕ порождение), затем ЗАМЕР НУЛЯ, и
    только потом ПОСТОЯННАЯ ЧАСТЬ.
    """
    if doors_missing:
        return "unmeasured", (
            f"объявленной двери порождения в этом интерпретаторе НЕТ "
            f"({'; '.join(doors_missing)}) — счёт был бы НИЖНЕЙ ГРАНИЦЕЙ под "
            f"видом счёта: НЕ ИЗМЕРЕНО")
    if foreign:
        return "unmeasured", (
            f"у модуля доставки есть вторая дверь порождения "
            f"({', '.join(sorted(foreign))}) сверх посчитанной "
            f"`{SPAWN_DOOR[0]}` — такие зовы идут МИМО `Popen`: НЕ ИЗМЕРЕНО")
    if state != "ok":
        return "unmeasured", ""
    if unparsed:
        return "unmeasured", (
            f"{unparsed} порождени(е/я) НЕ РАЗОБРАНО — что делал чужой процесс, "
            f"мера не знает; выдать это за «не перечисляет» значило бы объявить "
            f"нулём неизмеренное")
    if enum_full == 0:
        return "no_child_enum", ""
    if enum_half is None:
        return "unmeasured", ("дифференциал ПОРОЖДЕНИЯ НЕ СНЯТ — «перечисление "
                              "от набора НЕ зависит» и «растёт вместе с ним» "
                              "НЕРАЗЛИЧИМЫ")
    fixed = fixed_component(enum_full, enum_half, pages_full, pages_half or 0)
    if fixed >= min_enum:
        return "child_enum", ""
    return "enum_scaled", ""


def measure(root: Path, module_rel: str, payload: list, neighbour) -> dict:
    """Позвать КАЖДУЮ дверь на нагрузке и посчитать ОТКРЫТИЯ → отчёт."""
    module_path = root / module_rel
    try:
        src = module_path.read_text(encoding="utf-8")
    except OSError as exc:
        return {"outcome": "unmeasured",
                "why": f"модуль доставки не прочитан ({exc}) — НЕ ИЗМЕРЕНО"}
    foreign = foreign_read_doors(src)
    if foreign:
        return {"outcome": "unmeasured",
                "why": (f"у модуля доставки есть вторая дверь чтения "
                        f"({', '.join(sorted(foreign))}) сверх посчитанной "
                        f"`{COUNTED_READ_DOOR}` — счёт был бы НИЖНЕЙ ГРАНИЦЕЙ "
                        f"под видом счёта: НЕ ИЗМЕРЕНО")}
    names = neighbour.declared_doors(src)
    if not names:
        return {"outcome": "unmeasured",
                "why": (f"в модуле доставки нет ни одной функции с приставкой "
                        f"`{neighbour.DOOR_PREFIX}` — охват пуст, судить нечем: "
                        f"НЕ ИЗМЕРЕНО")}

    sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location("_ticc_delivery", module_path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except BaseException as exc:                                    # noqa: BLE001
        return {"outcome": "unmeasured",
                "why": (f"модуль доставки не ввезён ({type(exc).__name__}: "
                        f"{str(exc)[:160]}) — НЕ ИЗМЕРЕНО")}

    payload_set = {os.path.realpath(p) for p in payload}
    tally = {"tree": 0, "payload": 0, "walks": 0, "examples": [],
             "walk_doors": {}, "spawns": 0, "spawn_enum": 0,
             "spawn_point": 0, "spawn_unparsed": 0, "spawn_labels": {}}
    real_open = io.open

    def counting_open(file, *a, **k):
        kind = classify_open(file, payload_set)
        tally[kind] += 1
        if kind == "tree" and len(tally["examples"]) < 3:
            with contextlib.suppress(TypeError):
                tally["examples"].append(str(os.fspath(file))[-70:])
        return real_open(file, *a, **k)

    def bump_walk(door_name: str) -> None:
        tally["walks"] += 1
        tally["walk_doors"][door_name] = \
            tally["walk_doors"].get(door_name, 0) + 1

    def bump_spawn(argv) -> None:
        tally["spawns"] += 1
        kind, label = spawn_observe(argv, subcommand_door)
        tally[f"spawn_{kind}"] = tally.get(f"spawn_{kind}", 0) + 1
        tally["spawn_labels"][label] = \
            tally["spawn_labels"].get(label, 0) + 1

    def reset():
        tally.update({"tree": 0, "payload": 0, "walks": 0, "examples": [],
                      "walk_doors": {}, "spawns": 0, "spawn_enum": 0,
                      "spawn_point": 0, "spawn_unparsed": 0,
                      "spawn_labels": {}})

    #: Дверь разбора подкоманды — ВВЕЗЁННАЯ У СОСЕДА, своей копии нет (ADR-1343).
    #: Её НАЛИЧИЕ спрошено ВЫШЕ, у ввоза соседа (`_neighbour`), вместе с прочими
    #: четырьмя: второй отказ на то же утверждение дал бы ветку, НЕДОСТИЖИМУЮ ни
    #: для одной мутации, а такие ветки СНИМАЮТ, а не оставляют «на всякий».
    subcommand_door = neighbour._git_subcommand
    rows, buf = [], io.StringIO()
    #: Подменяются ОБА ИМЕНИ одного объекта: `Path.open` зовёт `io.open`,
    #: голый `open(...)` — `builtins.open`. Обёртка зовёт ПОДЛИННИК, поэтому
    #: настоящее открытие считается РОВНО один раз.
    #: Установка стои́т ОДИН раз и ВНЕ цикла, а возврат — ОДИН в `finally`.
    #: Прежняя редакция ставила подмену ВНУТРИ цикла и возвращала её ДВАЖДЫ —
    #: внутренним `finally` и внешним; мутационный прогон #1521 доказал, что
    #: внешний при этом НЕДОСТИЖИМ (мутация «возврат снят» ВЫЖИЛА при зелёном
    #: наборе). Возврат, которого не убьёт ни одна мутация, СНИМАЮТ, а не
    #: оставляют «на всякий случай»; здесь он оставлен ОДИН и стал несущим.
    io.open = counting_open
    builtins.open = counting_open
    restore_walks, walk_named, walk_missing = install_walk_counters(bump_walk)
    restore_spawn, spawn_named, spawn_missing = install_spawn_counter(bump_spawn)
    try:
        with contextlib.redirect_stdout(buf):
            mod.pin_delivery_bytes(payload)
        for name in names:
            fn = getattr(mod, name, None)
            if fn is None:
                rows.append({"door": name, "kind": "unmeasured", "tree": 0,
                             "payload": 0, "walks": 0, "walk_doors": {},
                             "spawns": 0, "spawn_enum": 0, "spawn_point": 0,
                             "spawn_unparsed": 0, "spawn_labels": {},
                             "examples": [],
                             "why": "двери нет в ввезённом модуле"})
                continue
            #: Счёт обнуляется ПЕРЕД каждой дверью: чтения слепка и чтения
            #: соседней двери этой двери не принадлежат.
            #: Аргумент ПРОИЗВОДЕН от ОБЪЯВЛЕННОГО рода первого параметра.
            #: Реализация ОДНА — соседа (ADR-1339); своей копии здесь нет, и
            #: это меряется `is`, а не именем: разойдись они, прибор звал бы
            #: двери РАЗНЫМИ соглашениями, то есть мерил бы разные нагрузки.
            built = neighbour.door_argument(mod, src, name, payload)
            #: Счёт обнуляется ПОСЛЕ построения: захват слепка зовёт ВНЕШНЮЮ
            #: дверь, и её открытия этой двери не принадлежат.
            reset()
            if built["state"] != "built":
                state, why = "unbuilt", built["reason"]
            else:
                state, why = "ok", ""
                try:
                    with contextlib.redirect_stdout(buf):
                        fn(built["arg"])
                except BaseException as exc:                        # noqa: BLE001
                    state = "raised"
                    why = (f"дверь подняла {type(exc).__name__}: "
                           f"{str(exc)[:140]} — НЕ ИЗМЕРЕНО")
            rows.append({"door": name, "state": state, "tree": tally["tree"],
                         "payload": tally["payload"], "walks": tally["walks"],
                         "walk_doors": dict(tally["walk_doors"]),
                         "spawns": tally["spawns"],
                         "spawn_enum": tally["spawn_enum"],
                         "spawn_point": tally["spawn_point"],
                         "spawn_unparsed": tally["spawn_unparsed"],
                         "spawn_labels": dict(tally["spawn_labels"]),
                         "examples": list(tally["examples"]), "why": why})
    finally:
        io.open = real_open
        builtins.open = real_open
        restore_walks()
        restore_spawn()

    return {"outcome": "measured", "why": "", "rows": rows,
            "doors": len(names), "counted_door": COUNTED_READ_DOOR,
            "walk_doors_counted": walk_named,
            "walk_doors_missing": walk_missing,
            "spawn_door_counted": spawn_named,
            "spawn_doors_missing": spawn_missing,
            "foreign_spawn": sorted(foreign_spawn_doors(src))}


def _child_tree_counts(root: Path, module_rel: str, paths: list) -> tuple:
    """Замер в ОТДЕЛЬНОМ процессе → ``({дверь: чтений вне набора}|None, причина)``.

    Второй пин запрещён инвариантом ADR-774, и это верно; значит вторая
    нагрузка требует ВТОРОГО процесса.
    """
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                     encoding="utf-8") as fh:
        fh.write("\n".join(paths))
        listing = fh.name
    try:
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()),
             "--repo-root", str(root), "--delivery-module", module_rel,
             "--payload-file", listing, "--no-differential", "--json"],
            capture_output=True, text=True, timeout=3600)
    except Exception as exc:                                        # noqa: BLE001
        return None, f"дочерний замер не запустился ({type(exc).__name__}: {exc})"
    finally:
        Path(listing).unlink(missing_ok=True)
    try:
        data = json.loads(proc.stdout)
    except Exception:                                               # noqa: BLE001
        tail = (proc.stderr or "").strip().splitlines()
        return None, (f"дочерний замер не отдал JSON (код {proc.returncode}: "
                      f"{tail[-1][:160] if tail else 'без текста'})")
    if data.get("outcome") != "measured":
        return None, f"дочерний замер: {data.get('why', 'без причины')}"
    #: ВСЕ ТРИ оси едут из дочернего замера вместе. Везти одну значило бы
    #: оставить прочие с ОДНОЙ точкой, а по одной точке «цена от набора НЕ
    #: зависит» и «растёт вместе с ним» НЕРАЗЛИЧИМЫ — тот же дефект, что первая
    #: редакция оси чтения лечила дифференциалом.
    return {r["door"]: {"tree": r.get("tree", 0),
                        "walks": r.get("walks", 0),
                        "walk_doors": r.get("walk_doors") or {},
                        "spawn_enum": r.get("spawn_enum", 0)}
            for r in data.get("rows") or []}, ""


def kind_key(path: str) -> tuple:
    """РОД файла набора → ключ. ЕДИНСТВЕННАЯ дверь рода файла.

    Двери доставки судят не «файл», а ФАЙЛ ОБЪЯВЛЕННОГО РОДА: `*.py` ·
    карточку трекера · `docs/decisions/INDEX.md`. Род и есть пара «каталог +
    расширение»: именно по ней дверь решает, есть ли её предмет в наборе.
    """
    return (os.path.dirname(path), os.path.splitext(path)[1])


def half_payload(payload: list) -> list:
    """Вторая нагрузка — ВЫБОРКА ЧЕРЕЗ ОДИН, СОХРАНЯЮЩАЯ РОД файлов.

    ⚠️ Первая редакция брала ПРЕФИКС (``payload[:n//2]``) и этим красила
    собственную находку в чистое. Замер 22.12, живой набор из 65 файлов:
    образец ``spa_core/analytics/*.py`` стои́т в умолчании ПОСЛЕДНИМ, поэтому в
    префиксе не было НИ ОДНОГО `*.py`, и дверь
    ``enforce_delivery_ref_provenance`` на половине КОРОТКОЗАМКНУЛАСЬ: 5537
    чтений против **0**. Прирост 0 → 5537 прошёл порог пропорциональности, и
    дверь, обходящая тень вершины ЦЕЛИКОМ, вышла «ПО НАБОРУ» — находка
    превратилась в чистое МОЛЧА.

    Поэтому половина обязана нести представителя КАЖДОГО рода: иначе мерка
    отвечает на вопрос «есть ли предмет двери в наборе», а не на нужный «растёт
    ли цена вместе с набором».
    """
    half = payload[::2]
    have = {kind_key(p) for p in half}
    for path in payload:
        key = kind_key(path)
        if key not in have:
            have.add(key)
            half.append(path)
    return half


def apply_differential(report: dict, root: Path, module_rel: str,
                       payload: list, threshold: int,
                       spawn_min: int = 1) -> dict:
    """Снять вторую нагрузку и проставить род КАЖДОЙ двери → тот же отчёт.

    Половина набора — не «поменьше», а СТРОГО МЕНЬШЕ при ≥ 1 странице: на
    равных наборах прирост нулевой у ОБЕИХ осей, и пропорциональность стала бы
    неразрешимой по построению.
    """
    pages_full = len(payload)
    half = half_payload(payload)
    counts, why = (None, "")
    if len(half) >= pages_full:
        why = ("вторая нагрузка не ВЫШЛА МЕНЬШЕ первой — прирост нулевой у "
               "обеих осей, пропорциональность НЕРАЗРЕШИМА")
    else:
        counts, why = _child_tree_counts(root, module_rel, half)
    report["differential"] = {"pages_half": len(half), "why": why,
                              "taken": counts is not None,
                              "kinds_full": len({kind_key(p) for p in payload}),
                              "kinds_half": len({kind_key(p) for p in half})}
    for row in report.get("rows") or []:
        seen = None if counts is None else counts.get(row["door"])
        half_tree = None if seen is None else seen.get("tree")
        half_walks = None if seen is None else seen.get("walks")
        half_enum = None if seen is None else seen.get("spawn_enum")
        row["tree_half"] = half_tree
        row["walks_half"] = half_walks
        row["spawn_enum_half"] = half_enum
        kind, reason = verdict_for(
            row.get("tree", 0), half_tree, row.get("payload", 0), pages_full,
            len(half), threshold, row.get("state", "ok"),
            row.get("why") or why)
        row["kind"] = kind
        if reason:
            row["why"] = reason
        walk_kind, walk_why = walk_verdict_for(
            row.get("walks", 0), half_walks, pages_full, len(half), threshold,
            row.get("state", "ok"), report.get("walk_doors_missing") or ())
        row["walk_kind"] = walk_kind
        row["walk_why"] = walk_why or (
            row.get("why", "") if walk_kind == "unmeasured" else "")
        spawn_kind, spawn_why = spawn_verdict_for(
            row.get("spawn_enum", 0), half_enum, row.get("spawn_unparsed", 0),
            pages_full, len(half), spawn_min, row.get("state", "ok"),
            report.get("spawn_doors_missing") or (),
            report.get("foreign_spawn") or ())
        row["spawn_kind"] = spawn_kind
        row["spawn_why"] = spawn_why or (
            row.get("why", "") if spawn_kind == "unmeasured" else "")
    return report


def seal_rows_without_differential(report: dict, threshold: int,
                                   pages_full: int,
                                   spawn_min: int = 1) -> dict:
    """Проставить род БЕЗ второй нагрузки (режим дочернего замера)."""
    for row in report.get("rows") or []:
        row["tree_half"] = None
        row["walks_half"] = None
        row["spawn_enum_half"] = None
        kind, reason = verdict_for(row.get("tree", 0), None,
                                   row.get("payload", 0), pages_full, None,
                                   threshold, row.get("state", "ok"),
                                   row.get("why") or "")
        row["kind"] = kind
        if reason:
            row["why"] = reason
        walk_kind, walk_why = walk_verdict_for(
            row.get("walks", 0), None, pages_full, None, threshold,
            row.get("state", "ok"), report.get("walk_doors_missing") or ())
        row["walk_kind"] = walk_kind
        row["walk_why"] = walk_why
        spawn_kind, spawn_why = spawn_verdict_for(
            row.get("spawn_enum", 0), None, row.get("spawn_unparsed", 0),
            pages_full, None, spawn_min, row.get("state", "ok"),
            report.get("spawn_doors_missing") or (),
            report.get("foreign_spawn") or ())
        row["spawn_kind"] = spawn_kind
        row["spawn_why"] = spawn_why
    return report


_LABEL = {
    "tree_index": "🚨 ОБХОДИТ ДЕРЕВО ",
    "fixed_small": "◻️ ПОСТОЯННАЯ МЕЛОЧЬ",
    "payload_scaled": "✅ ПО НАБОРУ      ",
    "payload_only": "✅ ТОЛЬКО НАБОР   ",
    "no_file_read": "⬜ НЕ ЧИТАЕТ ФАЙЛОВ",
    "unmeasured": "❔ НЕ ИЗМЕРЕНО    ",
}

#: Род оси ОБХОДА печатается СВОИМ словом, а не подмешивается к роду чтения:
#: единицы разные, и общий ярлык сказал бы, что их сложили.
_WALK_LABEL = {
    "tree_walk": "🚨 ОБХОДИТ КАТАЛОГИ",
    "walk_small": "◻️ обход мелкий",
    "walk_scaled": "✅ обход по набору",
    "no_walk": "⬜ не обходит",
    "unmeasured": "❔ обход НЕ ИЗМЕРЕН",
}


#: Род оси ПОРОЖДЕНИЯ печатается СВОИМ словом по той же причине, что и род
#: обхода: единицы разные (зов, перечисляющий ВСЮ вершину, и зов, читающий один
#: каталог), и общий ярлык сказал бы, что их сложили.
_SPAWN_LABEL = {
    "child_enum": "🚨 ПЕРЕЧИСЛЯЕТ ЧУЖИМ ПРОЦЕССОМ",
    "enum_scaled": "✅ перечисление по набору",
    "no_child_enum": "⬜ чужой процесс не перечисляет",
    "unmeasured": "❔ порождение НЕ ИЗМЕРЕНО",
}


def exit_code_for(report: dict) -> int:
    """Вердикт прибора → код возврата. ЕДИНСТВЕННАЯ дверь кода.

    Три исхода различимы (инв. #17): **0** — ЗАМЕР НУЛЯ предмета при полностью
    разобранном охвате · **1** — предмет НАЗВАН · **2** — НЕ ИЗМЕРЕНО с
    названной причиной. Находки И неизмеренное вместе дают **1** и СКАЗАННУЮ
    нижнюю границу: выдать их за ноль значило бы потерять находку, а за два —
    потерять её же под видом сбоя.
    """
    if report.get("outcome") != "measured":
        return UNMEASURED_EXIT
    rows = list(report.get("rows") or [])
    #: Предмет — ОБЪЕДИНЕНИЕ осей (ADR-1338). Спроси только ось чтения — и
    #: дверь, перечисляющая дерево без единого открытия, вернула бы код 0,
    #: то есть прибор объявил бы ЗАМЕРОМ НУЛЯ цену, которой не мерил.
    if any(r.get("kind") == "tree_index"
           or r.get("walk_kind") == "tree_walk"
           or r.get("spawn_kind") == "child_enum" for r in rows):
        return FOUND_EXIT
    if any(r.get("kind") == "unmeasured"
           or r.get("walk_kind") == "unmeasured"
           or r.get("spawn_kind") == "unmeasured" for r in rows):
        return UNMEASURED_EXIT
    return CLEAN_EXIT


def render(report: dict) -> str:
    """Отчёт → текст. ВЫБОР охвата и нагрузки ПЕЧАТАЕТСЯ (урок ADR-1219)."""
    out = []
    out.append(f"охват: дерево {report['repo_root']} · модуль доставки "
               f"{report['delivery_module']} ({report.get('module_whence', '?')})")
    out.append(f"нагрузка ({report.get('payload_whence', '?')}): "
               f"{report.get('payload_files', 0)} файл(ов) по образцам "
               f"{', '.join(report.get('payload_globs') or []) or '—'}")
    out.append(f"порог предмета: {report.get('threshold')} "
               f"({report.get('threshold_whence', '?')}) · "
               f"дверь счёта: {report.get('counted_door', COUNTED_READ_DOOR)}")
    if report.get("outcome") == "measured":
        #: Двери ОБХОДА печатаются ПОИМЁННО: «обходов 0» у двери, которая
        #: перечисляет каталоги чужой дверью, читается как ЗАМЕР НУЛЯ, и
        #: отличить его от немоты можно ТОЛЬКО по составу посчитанного.
        out.append("двери ОБХОДА посчитаны: " +
                   (", ".join(report.get("walk_doors_counted") or []) or "—") +
                   (" · НЕ НАЙДЕНЫ: " +
                    "; ".join(report["walk_doors_missing"])
                    if report.get("walk_doors_missing") else ""))
        #: Дверь ПОРОЖДЕНИЯ печатается по той же причине: «перечислений 0» у
        #: двери, порождающей процессы мимо посчитанной двери, читается как
        #: ЗАМЕР НУЛЯ, и отличить его от немоты можно ТОЛЬКО по составу.
        out.append("дверь ПОРОЖДЕНИЯ посчитана: " +
                   (", ".join(report.get("spawn_door_counted") or []) or "—") +
                   (" · НЕ НАЙДЕНА: " +
                    "; ".join(report["spawn_doors_missing"])
                    if report.get("spawn_doors_missing") else "") +
                   (" · ЧУЖАЯ ДВЕРЬ В МОДУЛЕ: " +
                    ", ".join(report["foreign_spawn"])
                    if report.get("foreign_spawn") else ""))
        out.append(f"порог ПЕРЕЧИСЛЕНИЯ ЧУЖИМ ПРОЦЕССОМ: "
                   f"{report.get('spawn_min')} "
                   f"({report.get('spawn_min_whence', '?')}) · "
                   f"перечисляющие зовы: "
                   f"{', '.join(sorted(ENUMERATING_GIT))}")
    if report.get("outcome") != "measured":
        out.append(f"❔ НЕ ИЗМЕРЕНО: {report.get('why')}")
        return "\n".join(out)
    diff = report.get("differential") or {}
    if diff.get("taken"):
        out.append(f"дифференциал снят ВТОРЫМ процессом: "
                   f"{diff.get('pages_half')} страниц(ы) против "
                   f"{report.get('payload_files')}; родов файлов сохранено "
                   f"{diff.get('kinds_half')} из {diff.get('kinds_full')} "
                   f"(половина — ВЫБОРКА ЧЕРЕЗ ОДИН, не префикс)")
    else:
        out.append(f"дифференциал НЕ СНЯТ: {diff.get('why') or 'причина не названа'}")
    rows = sorted(report.get("rows") or [],
                  key=lambda r: (-r.get("tree", 0), r["door"]))
    for row in rows:
        mark = _LABEL.get(row["kind"], row["kind"])
        half = row.get("tree_half")
        half_txt = "—" if half is None else str(half)
        walks_half = row.get("walks_half")
        wh_txt = "—" if walks_half is None else str(walks_half)
        walk_mark = _WALK_LABEL.get(row.get("walk_kind", "unmeasured"),
                                    row.get("walk_kind", "?"))
        out.append(f"  {mark} {row['door']}: вне набора {row.get('tree', 0)} "
                   f"(на половине набора {half_txt}) · набор "
                   f"{row.get('payload', 0)} · обходов каталогов "
                   f"{row.get('walks', 0)} (на половине {wh_txt}) "
                   f"[{walk_mark}]")
        if row.get("walk_doors"):
            out.append("      обход по дверям: " + " · ".join(
                f"{k} {v}" for k, v in sorted(row["walk_doors"].items())))
        if row.get("walk_why"):
            out.append(f"      обход: {row['walk_why']}")
        enum_half = row.get("spawn_enum_half")
        eh_txt = "—" if enum_half is None else str(enum_half)
        spawn_mark = _SPAWN_LABEL.get(row.get("spawn_kind", "unmeasured"),
                                      row.get("spawn_kind", "?"))
        out.append(f"      порождений {row.get('spawns', 0)}: перечисляющих "
                   f"{row.get('spawn_enum', 0)} (на половине {eh_txt}) · "
                   f"точечных {row.get('spawn_point', 0)} · НЕ РАЗОБРАНО "
                   f"{row.get('spawn_unparsed', 0)} [{spawn_mark}]")
        if row.get("spawn_labels"):
            out.append("      порождение по зовам: " + " · ".join(
                f"{k} {v}" for k, v in sorted(row["spawn_labels"].items())))
        if row.get("spawn_why"):
            out.append(f"      порождение: {row['spawn_why']}")
        if row.get("why"):
            out.append(f"      причина: {row['why']}")
        for ex in row.get("examples") or []:
            out.append(f"      пример: …{ex}")
    kinds, walk_kinds, spawn_kinds = {}, {}, {}
    for row in rows:
        kinds[row["kind"]] = kinds.get(row["kind"], 0) + 1
        wk = row.get("walk_kind", "unmeasured")
        walk_kinds[wk] = walk_kinds.get(wk, 0) + 1
        sk = row.get("spawn_kind", "unmeasured")
        spawn_kinds[sk] = spawn_kinds.get(sk, 0) + 1
    out.append("итог по родам ЧТЕНИЯ: " + " · ".join(
        f"{k} {v}" for k, v in sorted(kinds.items())))
    out.append("итог по родам ОБХОДА: " + " · ".join(
        f"{k} {v}" for k, v in sorted(walk_kinds.items())))
    out.append("итог по родам ПОРОЖДЕНИЯ: " + " · ".join(
        f"{k} {v}" for k, v in sorted(spawn_kinds.items())))
    read_subject = [r for r in rows if r["kind"] == "tree_index"]
    walk_subject = [r for r in rows if r.get("walk_kind") == "tree_walk"]
    spawn_subject = [r for r in rows if r.get("spawn_kind") == "child_enum"]
    #: Вилка считается по ОБЪЕДИНЕНИЮ дверей, а не по сумме осей: дверь,
    #: попавшая в предмет ОБЕИМИ осями, есть ОДНА дверь, и сложить их значило
    #: бы посчитать её дважды (дословный урок `run`/`Popen`, #1517).
    subject = ({r["door"] for r in read_subject}
               | {r["door"] for r in walk_subject}
               | {r["door"] for r in spawn_subject})
    unmeas = {r["door"] for r in rows
              if r["kind"] == "unmeasured" or r.get("walk_kind") == "unmeasured"
              or r.get("spawn_kind") == "unmeasured"}
    out.append(f"ВИЛКА населения предмета: {len(subject)} … "
               f"{len(subject | unmeas)} — неизмеренное нулём НЕ считается; "
               f"по оси ЧТЕНИЯ {len(read_subject)}, по оси ОБХОДА "
               f"{len(walk_subject)}, по оси ПОРОЖДЕНИЯ {len(spawn_subject)}")
    out.append("⚠️ оси ТРИ, и они НЕ СКЛАДЫВАЮТСЯ: чтения, обходы каталогов и "
               "перечисления ЧУЖИМ ПРОЦЕССОМ меряются разными единицами. До "
               "ADR-1338 обход печатался, но в род НЕ входил; до ADR-1343 "
               "перечисление чужим процессом не ловила НИ ОДНА дверь "
               "интерпретатора — дверь, у которой вершину обходит `git "
               "ls-tree`, выходила «не обходит», то есть ЗАМЕРОМ НУЛЯ той "
               "цены, которой прибор не мерил")
    out.append("— прибор только ЧИТАЕТ: карточек не двигает (инв. #14), ни "
               "risk-логики, ни data/ —")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--delivery-module", default=None,
                    help="модуль доставки; умолчание берётся У СОСЕДА-прибора "
                         "и ПЕЧАТАЕТСЯ")
    ap.add_argument("--payload", action="append", default=None,
                    help="образец нагрузки (повторяемый); умолчание ПЕЧАТАЕТСЯ")
    ap.add_argument("--pages", type=int, default=12,
                    help="потолок страниц НА ОБРАЗЕЦ; ПЕЧАТАЕТСЯ")
    ap.add_argument("--payload-file", default=None,
                    help="нагрузка СПИСКОМ путей (по одному в строке); "
                         "перекрывает образцы, ВЫБОР ПЕЧАТАЕТСЯ")
    ap.add_argument("--tree-min", type=int, default=None,
                    help="порог предмета; умолчание — РАЗМЕР НАБОРА (цена, "
                         "которую набор не объясняет), и оно ПЕЧАТАЕТСЯ")
    ap.add_argument("--spawn-min", type=int, default=1,
                    help="порог оси ПОРОЖДЕНИЯ: сколько перечисляющих зовов "
                         "чужому процессу, не объяснённых набором, делают "
                         "дверь предметом. Умолчание 1 — один `git ls-tree -r` "
                         "обходит ВСЮ вершину; ВЫБОР ПЕЧАТАЕТСЯ")
    ap.add_argument("--no-differential", action="store_true",
                    help="не снимать вторую нагрузку (режим дочернего замера)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve()
    neighbour, why = _neighbour(Path(__file__).resolve().parent)
    module_rel = args.delivery_module or (
        neighbour.DEFAULT_DELIVERY_MODULE if neighbour else "push_to_github.py")
    report = {"repo_root": str(root), "delivery_module": module_rel,
              "module_whence": "ВХОД" if args.delivery_module
              else "умолчание соседа-прибора",
              "counted_door": COUNTED_READ_DOOR}
    if neighbour is None:
        report.update({"outcome": "unmeasured", "why": why,
                       "payload_globs": [], "payload_whence": "—",
                       "payload_files": 0, "threshold": 0,
                       "threshold_whence": "—"})
        print(json.dumps(report, ensure_ascii=False) if args.json
              else render(report))
        return exit_code_for(report)

    if args.payload_file:
        globs = [f"список {args.payload_file}"]
        whence = "ВХОД-СПИСОК"
        payload = [ln for ln in Path(args.payload_file)
                   .read_text(encoding="utf-8").splitlines() if ln.strip()]
    else:
        globs = args.payload or list(neighbour.DEFAULT_PAYLOAD)
        whence = "ВХОД" if args.payload else "умолчание соседа-прибора"
        payload = neighbour.collect_payload(root, globs, args.pages)

    threshold = args.tree_min if args.tree_min is not None else len(payload)
    report.update({"payload_globs": globs, "payload_whence": whence,
                   "payload_files": len(payload), "threshold": threshold,
                   "threshold_whence": "ВХОД" if args.tree_min is not None
                   else "умолчание = размер набора",
                   "spawn_min": args.spawn_min,
                   "spawn_min_whence": "ВХОД" if args.spawn_min != 1
                   else "умолчание = 1 зов"})

    if not payload:
        report.update({"outcome": "unmeasured",
                       "why": (f"нагрузка пуста: ни один образец "
                               f"({', '.join(globs)}) не дал файла в дереве "
                               f"{root} — НЕ ИЗМЕРЕНО")})
    elif len(payload) < 2 and not args.no_differential:
        report.update({"outcome": "unmeasured",
                       "why": ("нагрузка несёт МЕНЬШЕ ДВУХ страниц — "
                               "дифференциал по набору снять НЕ С ЧЕГО: "
                               "НЕ ИЗМЕРЕНО")})
    else:
        report.update(measure(root, module_rel, payload, neighbour))
        if report.get("outcome") == "measured":
            if args.no_differential:
                seal_rows_without_differential(report, threshold, len(payload),
                                               args.spawn_min)
            else:
                apply_differential(report, root, module_rel, payload, threshold,
                                   args.spawn_min)

    print(json.dumps(report, ensure_ascii=False) if args.json else render(report))
    return exit_code_for(report)


if __name__ == "__main__":
    raise SystemExit(main())
