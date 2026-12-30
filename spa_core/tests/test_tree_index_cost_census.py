# -*- coding: utf-8 -*-
"""Приёмка прибора «дверь доставки платит ОБХОДОМ ДЕРЕВА, а не байтами набора».

Каждая проба — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: сцена воспроизводит то состояние, ради
которого мера написана, И обратную половину, где мера обязана МОЛЧАТЬ. Мера,
никогда не видевшая настоящей поломки, — украшение
(`.claude/rules/deployment.md` § «Проверка сторожа сторожей»).

Три свойства САМОЙ меры закреплены здесь, потому что без них она отвечала бы о
другом:

* ``io.open`` и ``builtins.open`` — ОДИН объект под ДВУМЯ именами, и подмена
  только ``builtins`` чтения через ``Path.read_text`` НЕ ЛОВИТ. Половина
  инъекции — та же бомба, что её отсутствие (`.claude/rules/deployment.md`
  § «ЛИЧНОСТЬ ПРОЦЕССА», п. «Инъекция обязана доходить до ПРОВОДКИ»);
* предмет класса — ПОСТОЯННАЯ часть цены (пересечение прямой по двум замерам),
  а не прирост и не строгое равенство: дверь, читающая И дерево, И по файлу на
  страницу, под обеими прежними мерками выходила «пропорциональной», то есть
  предмет в пять тысяч чтений исчезал МОЛЧА. Эта проба и покраснела на первой
  редакции мерки;
* обход каталогов в счёт НЕ складывается и печатается отдельным числом — иначе
  две разные операции сложились бы в одно число, как ``run`` и ``Popen``
  складывались в одну дверь, посчитанную дважды.
"""
from __future__ import annotations

import ast
import builtins
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "scripts" / "tree_index_cost_census.py"
_SPEC = importlib.util.spec_from_file_location("tree_index_cost_census", _SCRIPT)
ticc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ticc)


# ────────────────────────────── дверь счёта ОДНА ─────────────────────────────

def test_the_counted_door_is_one_object_under_two_names():
    """ЗАМЕР, а не объявление: на нём стои́т вся мерка.

    Разойдись объекты — подмена одного имени считала бы ПОЛОВИНУ чтений, и
    «обходит дерево» стало бы неотличимо от «читает только набор».
    """
    assert io.open is builtins.open


# ───────────────────────────────── род двери ─────────────────────────────────

def test_many_fixed_reads_outside_the_payload_are_the_subject():
    kind, why = ticc.verdict_for(5631, 5631, 0, 65, 32, 65, "ok", "")
    assert (kind, why) == ("tree_index", "")


def test_reads_growing_with_the_payload_are_not_the_subject():
    """ОБРАТНАЯ половина: цену объясняет ДОСТАВКА, а не дерево."""
    kind, _why = ticc.verdict_for(65, 32, 0, 65, 32, 10, "ok", "")
    assert kind == "payload_scaled"


def test_a_door_reading_the_tree_and_one_file_per_page_is_still_the_subject():
    """РАЗЛИЧАЮЩАЯ сцена: прирост ЕСТЬ, но он МЕНЬШЕ прироста набора.

    Под строгим равенством (`tree_full == tree_half`) такая дверь вышла бы
    «пропорциональной» — предмет уменьшился бы молча, и ровно эта мутация
    обязана краснеть ЗДЕСЬ.
    """
    kind, _why = ticc.verdict_for(5000 + 65, 5000 + 32, 0, 65, 32, 65, "ok", "")
    assert kind == "tree_index"


def test_the_fixed_component_is_the_intercept_of_two_measurements():
    """Наклон — цена доставки, постоянная — цена дерева. Классу своя."""
    assert ticc.fixed_component(16, 16, 8, 4) == 16        # чистое дерево
    assert ticc.fixed_component(8, 4, 8, 4) == 0           # чистая доставка
    assert ticc.fixed_component(5000 + 8, 5000 + 4, 8, 4) == 5000   # обе
    assert ticc.fixed_component(5, 5, 8, 8) == 5           # деления на ноль нет


def test_a_few_fixed_reads_below_the_threshold_are_a_named_kind():
    """Третий род во второй НЕ схлопывается: постоянная МЕЛОЧЬ — не находка."""
    kind, _why = ticc.verdict_for(3, 3, 0, 65, 32, 65, "ok", "")
    assert kind == "fixed_small"


def test_reading_only_the_payload_is_a_measurement():
    kind, _why = ticc.verdict_for(0, 0, 12, 65, 32, 65, "ok", "")
    assert kind == "payload_only"


def test_reading_nothing_at_all_is_a_measurement_of_zero():
    """Слепок ADR-774 отдаёт байты из памяти — это штатный ЧИСТЫЙ род."""
    kind, _why = ticc.verdict_for(0, 0, 0, 65, 32, 65, "ok", "")
    assert kind == "no_file_read"


def test_a_door_that_raised_is_unmeasured_with_its_own_reason():
    kind, why = ticc.verdict_for(0, 0, 0, 65, 32, 65, "raised",
                                 "дверь подняла AttributeError — НЕ ИЗМЕРЕНО")
    assert kind == "unmeasured"
    assert "AttributeError" in why


def test_tree_reads_without_a_differential_are_unmeasured_not_the_subject():
    """Без второй нагрузки роды НЕРАЗЛИЧИМЫ — выдать их за предмет нельзя."""
    kind, why = ticc.verdict_for(5631, None, 0, 65, None, 65, "ok", "")
    assert kind == "unmeasured"
    assert "дифференциал" in why


def test_zero_tree_reads_need_no_differential():
    """ОБРАТНАЯ половина: на нуле чтений вне набора второй прогон не нужен."""
    kind, _why = ticc.verdict_for(0, None, 1, 65, None, 65, "ok", "")
    assert _why == "" and kind == "payload_only"


def test_the_raised_state_outranks_the_zero_reading():
    """Порядок осей: «дверь упала» НИКОГДА не выдаётся за ЗАМЕР НУЛЯ."""
    kind, _why = ticc.verdict_for(0, 0, 0, 65, 32, 65, "raised", "упала")
    assert kind == "unmeasured"


# ────────────────────────── разделение «набор / дерево» ──────────────────────

def test_a_payload_path_reached_through_a_symlink_is_still_the_payload(tmp_path):
    """Не косметика: на этой машине `/tmp` САМ есть ссылка на `/private/tmp`.

    Сними разрешение пути — и файл набора, открытый дверью через ссылку, уйдёт
    в «вне набора», то есть предмет ВЫРАСТЕТ на ровном месте.
    """
    real_dir = tmp_path / "real"
    real_dir.mkdir()
    page = real_dir / "page.md"
    page.write_text("x", encoding="utf-8")
    link_dir = tmp_path / "link"
    os.symlink(str(real_dir), str(link_dir))
    payload = {os.path.realpath(str(page))}
    assert ticc.classify_open(link_dir / "page.md", payload) == "payload"
    assert ticc.classify_open(Path(str(page)), payload) == "payload"


def test_a_path_outside_the_payload_is_the_tree(tmp_path):
    page = tmp_path / "page.md"
    page.write_text("x", encoding="utf-8")
    other = tmp_path / "vocab.py"
    other.write_text("y", encoding="utf-8")
    payload = {os.path.realpath(str(page))}
    assert ticc.classify_open(other, payload) == "tree"


def test_a_name_that_is_neither_a_path_nor_a_descriptor_errs_toward_the_finding():
    """Непонятое имя — по-прежнему ``tree``: ошибаться мера обязана в находку.

    ⚠️ **Намеренная правка (ADR-1344, инв. #16: проверка РАЗДЕЛЕНА, а не
    ослаблена).** Прежде проба требовала ``classify_open(7) == "tree"`` и этим
    закрепляла РОВНО тот фантом, который замер #1527 назвал поимённо: номер
    дескриптора путём не является, файла дерева за ним нет ни одного, а
    считался он ЧТЕНИЕМ ВНЕ НАБОРА. Утверждение про НОМЕР переехало в
    ``test_a_descriptor_is_a_kind_of_its_own_not_a_tree_read`` (там он
    ``descriptor``), а здесь осталась его обратная половина — имя, о котором
    мера не знает НИЧЕГО. Таких стало СТРОЖЕ: раньше один род отвечал на два
    разных вопроса.
    """
    class _Nameless:
        pass

    assert ticc.classify_open(_Nameless(), {"/t/page.md"}) == "tree"


def test_a_descriptor_is_a_kind_of_its_own_not_a_tree_read():
    """ТОТ САМЫЙ фантом: номер дескриптора — третий род НАБЛЮДЕНИЯ (ADR-1344).

    ``io.open`` принимает и номер; `subprocess` зовёт её именно так, оборачивая
    каналы порождённого процесса. Замер #1527: у ``enforce_delivery_toolchain``
    таким был ВЕСЬ счёт оси чтения — 132 из 132.
    """
    assert ticc.classify_open(7, {"/t/page.md"}) == "descriptor"
    #: `bool` — тоже номер: `io.open(True)` открывает дескриптор 1.
    assert ticc.classify_open(True, {"/t/page.md"}) == "descriptor"


def test_the_attribution_ceiling_is_one_wrapper_per_captured_stream():
    """Потолок — ТРИ потока на порождение, и граница ВКЛЮЧАЮЩАЯ.

    ⚠️ Число ИЗМЕРЕНО (27.12): `capture_output=True` оставляет 2 обёртки, он же
    с `input=` — 3, один `stdout=PIPE` — 1. Первая редакция назвала потолок ДВА
    (взяв его у сцены с `capture_output`) и покраснела на ЖИВЫХ дверях: восемь
    из тринадцати вышли `unmeasured` на остатке в ОДНУ обёртку, а источником
    остатка оказался канал `stdin`.

    Зачёт идёт НЕРАВЕНСТВОМ: равенство было бы неверно в сторону «чисто» у
    двери, захватившей один поток. Остаток сверх потолка — НЕ ИЗМЕРЕНО.
    """
    assert ticc.descriptor_attribution(0, 0) == (True, "")
    assert ticc.descriptor_attribution(3, 1)[0] is True, "граница ВКЛЮЧАЮЩАЯ"
    assert ticc.descriptor_attribution(2, 1)[0] is True
    assert ticc.descriptor_attribution(132, 66)[0] is True
    explained, why = ticc.descriptor_attribution(4, 1)
    assert explained is False
    #: Причина НАЗЫВАЕТ оба числа: «не измерено» без них неотличимо от отказа
    #: по другому поводу.
    assert "4" in why and "3" in why and "НЕ ИЗМЕРЕНО" in why, why


def test_an_unexplained_descriptor_turns_the_reading_axis_unmeasured():
    """Дескриптор, которому нечем объясниться, не ноль и не находка."""
    kind, why = ticc.verdict_for(9, 9, 0, 65, 33, 65, "ok", "",
                                 descriptors=20, spawns=1)
    assert kind == "unmeasured", (kind, why)
    #: ОБРАТНАЯ половина: те же чтения, но обёртки ОБЪЯСНЕНЫ — ось отвечает.
    kind, _ = ticc.verdict_for(9, 9, 0, 65, 33, 65, "ok", "",
                               descriptors=8, spawns=4)
    assert kind != "unmeasured", kind


def test_the_attribution_is_asked_before_the_measured_zero():
    """Порядок несущий: иначе дверь с дескрипторами вышла бы «не читает файлов».

    ``no_file_read`` таблица прибора зовёт ШТАТНЫМ ЧИСТЫМ родом. Спроси «а ноль
    ли это» раньше зачёта — и цена, которой мера не мерила, вышла бы ЗАМЕРОМ
    НУЛЯ (инв. #17).
    """
    kind, why = ticc.verdict_for(0, 0, 0, 65, 33, 65, "ok", "",
                                 descriptors=5, spawns=0)
    assert kind == "unmeasured", (kind, why)
    #: ОБРАТНАЯ половина: без дескрипторов тот же ноль остаётся ЗАМЕРОМ НУЛЯ.
    kind, _ = ticc.verdict_for(0, 0, 0, 65, 33, 65, "ok", "",
                               descriptors=0, spawns=0)
    assert kind == "no_file_read", kind


def test_the_raised_state_outranks_the_attribution():
    """Дверь, поднявшая исключение, о цене не сказала НИЧЕГО — и причина ЕЁ."""
    kind, why = ticc.verdict_for(0, None, 0, 65, 33, 65, "raised",
                                 "дверь подняла RuntimeError",
                                 descriptors=99, spawns=0)
    assert kind == "unmeasured" and "RuntimeError" in why, (kind, why)


def test_the_reading_axis_has_no_copy_of_the_attribution_rule(monkeypatch):
    """Правило зачёта живёт в ОДНОЙ двери, и это меряется ПОВЕДЕНИЕМ.

    Своя копия сравнения у вердикта означала бы, что две меры судят обёртки
    РАЗНЫМИ правилами под одним словом «объяснено» (урок ADR-1073 о двух копиях
    разбора). Имя функции на этот вопрос не отвечает — отвечает то, доходит ли
    до вердикта ЕЁ ответ.
    """
    monkeypatch.setattr(ticc, "descriptor_attribution",
                        lambda d, s: (False, "подменённый зачёт"))
    kind, why = ticc.verdict_for(0, 0, 0, 65, 33, 65, "ok", "",
                                 descriptors=0, spawns=0)
    assert (kind, why) == ("unmeasured", "подменённый зачёт"), (kind, why)
    #: ОБРАТНАЯ половина: подмена, говорящая «объяснено», вердикт не трогает.
    monkeypatch.setattr(ticc, "descriptor_attribution",
                        lambda d, s: (True, ""))
    kind, _ = ticc.verdict_for(0, 0, 0, 65, 33, 65, "ok", "",
                               descriptors=99, spawns=0)
    assert kind == "no_file_read", kind


def test_a_bytes_name_is_resolved_and_not_counted_twice(tmp_path):
    page = tmp_path / "page.md"
    page.write_text("x", encoding="utf-8")
    payload = {os.path.realpath(str(page))}
    assert ticc.classify_open(os.fsencode(str(page)), payload) == "payload"


# ─────────────────────── вторая дверь чтения (вопрос по AST) ─────────────────

def test_a_second_read_door_is_found_by_ast():
    assert ticc.foreign_read_doors("import os\nos.open('/t', 0)\n") == {"os.open"}


def test_codecs_open_is_a_second_read_door():
    assert ticc.foreign_read_doors(
        "import codecs\ncodecs.open('/t')\n") == {"codecs.open"}


def test_the_counted_door_alone_is_clean():
    """ОБРАТНАЯ половина: `open`/`Path.read_text` — посчитанная дверь."""
    src = "from pathlib import Path\nPath('/t').read_text()\nopen('/t').read()\n"
    assert ticc.foreign_read_doors(src) == set()


def test_a_same_named_attribute_on_another_base_is_not_a_read_door():
    """РАЗЛИЧАЮЩАЯ сцена: `self.open()` — не `os.open()`."""
    assert ticc.foreign_read_doors(
        "class A:\n    def f(self):\n        self.open()\n        self.read()\n"
    ) == set()


# ──────────────────────────── сосед как ЕДИНСТВЕННАЯ дверь ───────────────────

def test_the_real_neighbour_carries_every_door_this_prober_borrows():
    """Положительный контроль на НАСТОЯЩЕМ дереве: перечень дверей — ЕГО."""
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    assert callable(mod.declared_doors) and callable(mod.collect_payload)


def test_a_missing_neighbour_is_unmeasured_with_a_named_reason(tmp_path):
    mod, why = ticc._neighbour(tmp_path)
    assert mod is None
    assert "НЕ ИЗМЕРЕНО" in why and ticc.NEIGHBOUR_PROBER in why


def test_a_neighbour_without_the_borrowed_door_is_unmeasured(tmp_path):
    (tmp_path / ticc.NEIGHBOUR_PROBER).write_text(
        "DEFAULT_PAYLOAD = ()\nDEFAULT_DELIVERY_MODULE = 'x.py'\n"
        "def collect_payload(root, globs, cap):\n    return []\n",
        encoding="utf-8")
    mod, why = ticc._neighbour(tmp_path)
    assert mod is None
    assert "declared_doors" in why


def test_a_neighbour_that_will_not_import_is_unmeasured(tmp_path):
    (tmp_path / ticc.NEIGHBOUR_PROBER).write_text("(", encoding="utf-8")
    mod, why = ticc._neighbour(tmp_path)
    assert mod is None
    assert "не ввезён" in why


# ─────────────────────────────── сцена-дерево ────────────────────────────────

_FAKE_DELIVERY = '''
import ast
import io
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path

TREE = "{tree}"


def _fake_tar_program():
    """Ссылка на работающий интерпретатор ПОД ИМЕНЕМ `tar`.

    Сцена производит чужую программу САМА — так у неё нет НИ ОДНОЙ зависимости
    от того, какие программы есть на хосте (дословный урок § «GIT-ОКРУЖЕНИЕ» о
    необъявленном входе хоста, и тот же приём, что у
    `enforce_delivery_asks_a_stranger`). Имя `tar` выбирает лишь, КАК читать
    операнды; поток же мера считает у того, что программе ПЕРЕДАНО, поэтому
    сцена не зависит и от того, что эта программа делает.
    Лежит ВНЕ дерева намеренно: лишняя запись в каталоге дерева сдвинула бы
    счёт ИМЁН у соседних дверей, то есть сцена одной оси испортила бы другую.
    """
    where = Path(TREE).parent / "bin"
    where.mkdir(parents=True, exist_ok=True)
    link = where / "tar"
    if not link.exists():
        os.symlink(sys.executable, link)
    return str(link)


def _fake_tar_stream(members: int) -> bytes:
    """Поток `tar` РОВНО с ``members`` записями. Пишет `tarfile`, не руками."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for i in range(members):
            info = tarfile.TarInfo("member-%d.txt" % i)
            info.size = 0
            tf.addfile(info)
    return buf.getvalue()


def _fake_fat_tar_stream(members: int, each: int) -> bytes:
    """Поток `tar` с ``members`` записями, КАЖДАЯ по ``each`` байт.

    Нужен затем, что `_fake_tar_stream` даёт записи НУЛЕВОГО размера: счёт
    записей у двух потоков тогда РАВЕН, а ОБЪЁМ — нет, и только на такой паре
    ось РАЗМЕРА ПОТОКА отличима от оси ЗАПИСЕЙ.
    """
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for i in range(members):
            info = tarfile.TarInfo("member-%d.txt" % i)
            info.size = each
            tf.addfile(info, io.BytesIO(b"B" * each))
    return buf.getvalue()


def pin_delivery_bytes(file_args, allow_drift=False, runner_file=None):
    return {{"taken": True}}


def enforce_delivery_walks_the_tree(file_args: list, allow=False, runner_file=None,
                                    branch="main"):
    #: ЧЕРЕЗ `Path.read_text` — то есть через `io.open`, а НЕ через `builtins`.
    for path in sorted((Path(TREE) / "vocab").glob("*.txt")):
        path.read_text(encoding="utf-8")


def enforce_delivery_reads_the_payload(file_args: list, allow=False, runner_file=None,
                                       branch="main"):
    #: Голым `open(...)` — то есть через `builtins.open`.
    for path in file_args:
        with open(path, "r", encoding="utf-8") as fh:
            fh.read()


def enforce_delivery_one_outside_file_per_page(file_args: list, allow=False,
                                               runner_file=None, branch="main"):
    for i, _page in enumerate(file_args):
        (Path(TREE) / "vocab" / ("%d.txt" % (i % 8))).read_text(encoding="utf-8")


def enforce_delivery_two_fixed_files(file_args: list, allow=False, runner_file=None,
                                     branch="main"):
    for name in ("0.txt", "1.txt"):
        (Path(TREE) / "vocab" / name).read_text(encoding="utf-8")


def enforce_delivery_silent(file_args: list, allow=False, runner_file=None,
                            branch="main"):
    return []


#: ─── ВОСЬМАЯ ось (ADR-1362): РАЗМЕР ЧТЕНИЯ ───────────────────────────────
#: Фикстуры лежат ВНЕ дерева намеренно (как и `bin/` у сцены `tar`): лишняя
#: запись в каталоге дерева сдвинула бы счёт ИМЁН у соседних дверей, то есть
#: сцена одной оси испортила бы другую. Для `classify_open` они всё равно
#: «вне набора», а это и есть то, что ось судит.
def _vol(name: str) -> str:
    return str(Path(TREE).parent / "vol" / name)


def enforce_delivery_reads_a_fat_file_outside_the_payload(file_args: list,
                                                          allow=False,
                                                          runner_file=None,
                                                          branch="main"):
    #: ОДНО открытие, а объём — тысячи СИМВОЛОВ. До восьмой оси эта дверь была
    #: НЕОТЛИЧИМА от двери, прочитавшей один байт: у обеих «чтений 1».
    Path(_vol("fat.txt")).read_text(encoding="utf-8")


def enforce_delivery_reads_bytes_outside_the_payload(file_args: list,
                                                     allow=False,
                                                     runner_file=None,
                                                     branch="main"):
    #: ДВОИЧНЫЙ режим — единица БАЙТЫ, и с символами она не складывается.
    Path(_vol("fat.bin")).read_bytes()


def enforce_delivery_reads_the_lines_at_once(file_args: list, allow=False,
                                             runner_file=None, branch="main"):
    #: `readlines` отдаёт СПИСОК: `len` у него есть ЧИСЛО СТРОК, то есть снова
    #: счёт событий. Объём — СУММА размеров кусков.
    with open(_vol("lines.txt"), "r", encoding="utf-8") as fh:
        fh.readlines()


def enforce_delivery_iterates_the_lines(file_args: list, allow=False,
                                        runner_file=None, branch="main"):
    #: `__next__` — ПОЛНОЦЕННАЯ дверь чтения, и отдать её через `__getattr__`
    #: нельзя: интерпретатор ищет протокольные методы у ТИПА.
    with open(_vol("lines.txt"), "r", encoding="utf-8") as fh:
        for _line in fh:
            pass


def enforce_delivery_reads_into_a_buffer(file_args: list, allow=False,
                                         runner_file=None, branch="main"):
    #: `readinto` возвращает ЧИСЛО записанных байт, а не байты: `len` у `int`
    #: не определён вовсе, и размер здесь есть САМ ВОЗВРАТ.
    with open(_vol("fat.bin"), "rb") as fh:
        fh.readinto(bytearray(64))


def enforce_delivery_only_peeks(file_args: list, allow=False, runner_file=None,
                                branch="main"):
    #: ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ подсмотренного: `peek` байты НЕ ПОТРЕБЛЯЕТ, и в
    #: объём они не входят. Промолчи о них — дверь вышла бы «не прочла ни
    #: байта», то есть замером нуля неизмеренного.
    with open(_vol("fat.bin"), "rb") as fh:
        fh.peek(4)


def enforce_delivery_reads_through_the_escape_hatch(file_args: list,
                                                    allow=False,
                                                    runner_file=None,
                                                    branch="main"):
    #: ЛАЗЕЙКА: `.buffer` отдаёт ПОДЛИННЫЙ объект, и чтение через него не
    #: задевает ни одного посчитанного метода. Ось обязана назвать это
    #: НЕ ИЗМЕРЕНО, а не ответить «прочитано столько-то».
    with open(_vol("fat.txt"), "r", encoding="utf-8") as fh:
        fh.buffer.read()


def enforce_delivery_writes_outside_the_payload(file_args: list, allow=False,
                                                runner_file=None,
                                                branch="main"):
    #: Открытие НА ЗАПИСЬ: читать нечего, и это ЗАМЕР НУЛЯ, а не НЕРАСКРЫТАЯ
    #: ФОРМА. Объяви его немотой — и ось гасла бы на каждой пишущей двери.
    with open(_vol("out.txt"), "w", encoding="utf-8") as fh:
        fh.write("x")


def enforce_delivery_only_walks(file_args: list, allow=False, runner_file=None,
                                branch="main"):
    for _entry in os.scandir(TREE):
        pass


def enforce_delivery_only_when_the_tail_kind_is_present(file_args: list, allow=False,
                                                        runner_file=None,
                                                        branch="main"):
    #: Предмет двери — файл РОДА `.py`, и в умолчании он лежит в ХВОСТЕ набора.
    #: На половине-ПРЕФИКСЕ такая дверь короткозамыкается, и обход дерева
    #: читается как «ПО НАБОРУ» — ровно дефект, найденный замером 22.12.
    if not any(str(p).endswith(".py") for p in file_args):
        return []
    for path in sorted((Path(TREE) / "vocab").glob("*.txt")):
        path.read_text(encoding="utf-8")
    return []


def enforce_delivery_only_walks_the_whole_tree(file_args: list, allow=False,
                                               runner_file=None,
                                               branch="main"):
    #: ПЕРЕЧИСЛЯЕТ дерево и НЕ ОТКРЫВАЕТ ни одного файла. До ADR-1338 такая
    #: дверь выходила `no_file_read` — родом, который таблица прибора зовёт
    #: «штатный ЧИСТЫЙ род»: цена НЕ ИЗМЕРЕНА, а вердикт — ЗАМЕР НУЛЯ.
    for _dirpath, _dirnames, _files in os.walk(Path(TREE) / "walk"):
        pass


def enforce_delivery_walks_an_empty_directory(file_args: list, allow=False,
                                             runner_file=None, branch="main"):
    #: ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ оси ИМЁН (ADR-1357): перечисление ЕСТЬ, а имён
    #: НОЛЬ. До оси имён такая дверь была неотличима от двери, получившей
    #: тридцать тысяч имён: у обеих «обходов 1».
    list(os.scandir(Path(TREE) / "walk" / "d0"))


def enforce_delivery_abandons_the_enumeration(file_args: list, allow=False,
                                              runner_file=None, branch="main"):
    #: ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ ИСХОДА: перечисление закрыто ДО исчерпания.
    #: Счёт имён при этом ТОЧЕН («сколько ПОЛУЧИЛА»), а вот «сколько их В
    #: КАТАЛОГЕ» он не отвечает — ось обязана различать эти два утверждения и
    #: НЕ обращаться в НЕ ИЗМЕРЕНО: исход-то как раз ОБЪЯВЛЕН.
    with os.scandir(Path(TREE) / "walk") as it:
        next(it)


def enforce_delivery_drops_the_enumeration_on_the_floor(file_args: list,
                                                        allow=False,
                                                        runner_file=None,
                                                        branch="main"):
    #: ТРЕТИЙ ИСХОД оси ИМЁН: итератор брошен сборщику мусора, и исхода он не
    #: объявляет ВОВСЕ. Разница «зовов − исходов» есть ровно та цена, о которой
    #: ось молчала бы, поэтому род обязан стать НЕ ИЗМЕРЕНО, а не счётом.
    for _entry in os.scandir(Path(TREE) / "walk"):
        break


def enforce_delivery_walks_once_per_page(file_args: list, allow=False,
                                         runner_file=None, branch="main"):
    #: ОБРАТНАЯ половина: обход РАСТЁТ вместе с набором, постоянной части нет.
    for _page in file_args:
        list(os.scandir(Path(TREE) / "walk"))


def enforce_delivery_gets_long_names(file_args: list, allow=False,
                                     runner_file=None, branch="main"):
    #: ПРЕДМЕТ ДЕВЯТОЙ оси (ADR-1363): имён РОВНО столько же, сколько у
    #: `enforce_delivery_walks_the_empty_walk_dir`, а объём их — в полсотни раз
    #: больше. До девятой оси эти две двери прибор не различал НИЧЕМ.
    for _entry in os.scandir(Path(TREE) / "walklong"):
        pass


def enforce_delivery_gets_short_names(file_args: list, allow=False,
                                      runner_file=None, branch="main"):
    #: ОБРАТНАЯ половина того же контроля: ТОТ ЖЕ счёт имён, объём МАЛЫЙ.
    for _entry in os.scandir(Path(TREE) / "walk"):
        pass


def enforce_delivery_gets_cyrillic_names(file_args: list, allow=False,
                                         runner_file=None, branch="main"):
    #: ЕДИНИЦЫ: те же имена дают РАЗНЫЕ числа символов и байтов.
    for _entry in os.scandir(Path(TREE) / "walkru"):
        pass


def enforce_delivery_lists_names_as_bytes(file_args: list, allow=False,
                                          runner_file=None, branch="main"):
    #: ФОРМА `bytes` — ЗАМЕР, а не догадка: `os.listdir`, которому дали байты,
    #: отдаёт БАЙТЫ, и единица у такого имени ДРУГАЯ. Сцена нужна затем, что
    #: без неё ветка «байтовое имя» в двери размера была бы недостижимой.
    os.listdir(os.fsencode(str(Path(TREE) / "walk")))


def enforce_delivery_gets_few_huge_names(file_args: list, allow=False,
                                         runner_file=None, branch="main"):
    #: РАЗЛИЧАЮЩАЯ дверь ВИЛКИ: имён ВСЕГО ТРИ (ось имён назовёт мелочью), а
    #: объём их — шестьсот символов (ось РАЗМЕРА ИМЕНИ назовёт предметом).
    #: Эта дверь попадает в объединение ТОЛЬКО девятой осью.
    for _entry in os.scandir(Path(TREE) / "walkfew"):
        pass


def enforce_delivery_gets_middling_names(file_args: list, allow=False,
                                         runner_file=None, branch="main"):
    #: РАЗЛИЧАЮЩАЯ дверь ПОРОГА: двадцать символов имён — больше объёма
    #: СОДЕРЖИМОГО набора (8) и меньше объёма его ИМЁН (32).
    for _entry in os.scandir(Path(TREE) / "walktiny"):
        pass


def enforce_delivery_gets_names_per_page(file_args: list, allow=False,
                                         runner_file=None, branch="main"):
    #: ОБРАТНАЯ половина ПРОПОРЦИОНАЛЬНОСТИ: объём имён растёт ВМЕСТЕ с
    #: набором, постоянной части нет — род обязан выйти `name_volume_scaled`.
    for _page in file_args:
        for _entry in os.scandir(Path(TREE) / "walklong"):
            pass


def enforce_delivery_only_globs_the_whole_tree(file_args: list, allow=False,
                                               runner_file=None,
                                               branch="main"):
    #: ПЕРЕЧИСЛЯЕТ дерево через `Path.rglob` и НЕ ОТКРЫВАЕТ ни одного файла.
    #: До ADR-1342 такая дверь выходила `no_walk` («не обходит»), потому что
    #: глоббер `pathlib` идёт НЕ через модульное имя `os.scandir`, а через
    #: `glob._StringGlobber.scandir` — встроенный `os.scandir`, ЗАХВАЧЕННЫЙ в
    #: атрибут класса при импорте. Цена НЕ ИЗМЕРЕНА, а вердикт — ЗАМЕР НУЛЯ.
    for _entry in (Path(TREE) / "walk").rglob("*"):
        pass


def enforce_delivery_only_lists_one_directory(file_args: list, allow=False,
                                              runner_file=None, branch="main"):
    #: ВТОРОЙ системный вызов перечисления. На 3.13 `Path.iterdir` идёт не
    #: через него, но дверь от этого не перестаёт быть дверью.
    os.listdir(Path(TREE) / "walk")


def enforce_delivery_iterdirs_one_directory(file_args: list, allow=False,
                                            runner_file=None, branch="main"):
    #: Контроль ДВОЙНОГО СЧЁТА: `Path.iterdir` идёт через МОДУЛЬНОЕ имя
    #: `os.scandir`. Делегируй глоббер в то же имя — и одно перечисление
    #: считалось бы ДВАЖДЫ (урок `run`/`Popen`, #1517).
    list((Path(TREE) / "walk").iterdir())


def enforce_delivery_asks_a_child_to_enumerate(file_args: list, allow=False,
                                               runner_file=None, branch="main"):
    #: ПЕРЕЧИСЛЯЕТ вершину ЧУЖИМ ПРОЦЕССОМ и не открывает ни файла, и ни одна
    #: дверь интерпретатора этого не ловит ПО ПОСТРОЕНИЮ. До ADR-1343 такая
    #: дверь выходила `no_walk` («не обходит») — родом, который таблица прибора
    #: зовёт штатным ЧИСТЫМ: цена НЕ ИЗМЕРЕНА, а вердикт — ЗАМЕР НУЛЯ.
    subprocess.run(["git", "ls-tree", "-r", "HEAD"], cwd=TREE,
                   capture_output=True)


def enforce_delivery_asks_a_child_one_point_question(file_args: list, allow=False,
                                                     runner_file=None,
                                                     branch="main"):
    #: ОБРАТНАЯ половина: чужой процесс позван, но спрошен ТОЧЕЧНО. Свести его
    #: с перечисляющим значило бы объявить предметом КАЖДУЮ дверь, спросившую
    #: вершину о её существовании (находка `cat-file -e` у соседа, ADR-1339).
    subprocess.run(["git", "rev-parse", "--git-dir"], cwd=TREE,
                   capture_output=True)


def enforce_delivery_asks_a_child_per_page(file_args: list, allow=False,
                                           runner_file=None, branch="main"):
    #: ОБРАТНАЯ половина по ПРОПОРЦИОНАЛЬНОСТИ: перечисление растёт вместе с
    #: набором, постоянной части нет — предметом это не является.
    for _page in file_args:
        subprocess.run(["git", "ls-tree", "-r", "HEAD"], cwd=TREE,
                       capture_output=True)


def enforce_delivery_asks_a_stranger(file_args: list, allow=False,
                                     runner_file=None, branch="main"):
    #: ТРЕТИЙ ИСХОД: порождена программа, о которой НЕТ НИ ОДНОГО ПЕРЕЧНЯ. Что
    #: она делала, мера не знает, и выдать это за «не перечисляет» значило бы
    #: объявить нулём неизмеренное (инв. #17).
    #: ⚠️ ИЗМЕНЕНО циклом #1529 (ADR-1345), и это НЕ ослабление, а ПОЧИНКА
    #: СЦЕНЫ: прежде дверь звала `sys.executable -c "pass"`, а с ADR-1345
    #: питонов ребёнок с `-c` СУДИТСЯ (программа лежит в argv и разбирается),
    #: то есть «чужим» он быть перестал и сцена перестала выражать свой
    #: предмет. Чужая программа ПРОИЗВОДИТСЯ САМОЙ СЦЕНОЙ — ссылкой на
    #: работающий интерпретатор под именем, которого нет ни в одном перечне;
    #: так у сцены нет НИ ОДНОЙ зависимости от того, какие программы есть на
    #: хосте (дословный урок § «GIT-ОКРУЖЕНИЕ» — необъявленный вход хоста).
    stranger = Path(TREE) / "stranger-with-no-register"
    if not stranger.exists():
        os.symlink(sys.executable, stranger)
    subprocess.run([str(stranger), "-c", "pass"], capture_output=True)


def enforce_delivery_asks_a_child_with_three_streams(file_args: list, allow=False,
                                                     runner_file=None,
                                                     branch="main"):
    #: ТРЕТИЙ КАНАЛ, и он ИЗМЕРЕН, а не предположен: `input=` открывает ещё и
    #: `stdin`, поэтому ОДНО порождение оставляет ТРИ обёртки. Потолок в ДВЕ
    #: обёртки объявил бы эту дверь НЕ ИЗМЕРЕННОЙ — ровно то, чем первая
    #: редакция зачёта покраснела на восьми живых дверях.
    subprocess.run([sys.executable, "-c", "pass"], capture_output=True,
                   input=b"")


def enforce_delivery_opens_a_bare_descriptor(file_args: list, allow=False,
                                             runner_file=None, branch="main"):
    #: ТРЕТИЙ ИСХОД оси ЧТЕНИЯ (ADR-1344): дескриптор открыт, а порождения,
    #: которое объяснило бы его обёрткой канала, НЕТ НИ ОДНОГО. Зачесть такой
    #: счёт значило бы уменьшить предмет НЕИЗМЕРЕННЫМ.
    read_fd, write_fd = os.pipe()
    os.close(write_fd)
    with open(read_fd, "rb") as fh:
        fh.read()


def enforce_delivery_asks_a_child_for_many_records(file_args: list, allow=False,
                                                   runner_file=None,
                                                   branch="main"):
    #: ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ оси ЗАПИСЕЙ: перечисляющий ребёнок отдаёт ДВАДЦАТЬ
    #: записей, и это число от набора НЕ зависит. До оси записей такая дверь
    #: была неотличима от двери, спросившей у ребёнка ОДНУ запись: у обеих
    #: «перечисляющих порождений 1».
    subprocess.run([_fake_tar_program(), "-t", "-f", "-"],
                   input=_fake_tar_stream(20), capture_output=True)


def enforce_delivery_asks_a_child_for_records_per_page(file_args: list,
                                                       allow=False,
                                                       runner_file=None,
                                                       branch="main"):
    #: ОБРАТНАЯ половина по ПРОПОРЦИОНАЛЬНОСТИ: записи РАСТУТ вместе с набором,
    #: постоянной части нет — предметом это не является.
    for _page in file_args:
        subprocess.run([_fake_tar_program(), "-t", "-f", "-"],
                       input=_fake_tar_stream(20), capture_output=True)


def enforce_delivery_lets_a_child_burn_the_cpu(file_args: list, allow=False,
                                               runner_file=None,
                                               branch="main"):
    #: Сцена ДВЕНАДЦАТОЙ оси (ADR-1366): ребёнок ЖЖЁТ ПРОЦЕССОР, а в СВОЁМ
    #: процессе дверь не делает почти ничего. Для одиннадцати соседних осей
    #: такая дверь неотличима от `enforce_delivery_asks_a_child_one_point_question`:
    #: порождение ОДНО, поток КОРОТКИЙ, обходов нет, чтений нет. Различить их
    #: может ТОЛЬКО работа ребёнка — и в этом доказательство, что ось новая.
    #: ⚠️ **Намеренная правка ADR-1369 (инв. #16): НАГРУЗКА ПОДНЯТА, а не
    #: утверждение ослаблено.** С `range(3000000)` (≈0,12 с ЦПУ) разница сторон
    #: у этой двери сравнялась с ИЗМЕРЕННЫМ шумом, и род уехал в
    #: `spawn_work_noise_bound` — то есть сцена перестала различать двери по
    #: вине собственной мелкости, а не по вине кода. Ослабить проверку до
    #: «любой род, лишь бы разный» значило бы спрятать предмет ADR-1369 в той
    #: самой пробе, которая его сторожит. Цена замерена: ≈1,2 с ЦПУ на зов,
    #: по четыре зова на сцену.
    subprocess.run([sys.executable, "-c",
                    "sum(i * i for i in range(20000000))"],
                   capture_output=True)


def enforce_delivery_lets_a_child_sleep(file_args: list, allow=False,
                                        runner_file=None, branch="main"):
    #: ОБРАТНАЯ половина по ЕДИНИЦЕ: ребёнок висит на СТЕНЕ и не жжёт
    #: процессор. Меряй ось стенными секундами — и этот ребёнок стал бы
    #: «дороже» жгущего; замер 30.12 назвал расхождение: 1,051 с стены при
    #: 0,0078 с ЦПУ. Сцена и есть то, что делает выбор единицы ПРОВЕРЯЕМЫМ.
    subprocess.run([sys.executable, "-c", "import time; time.sleep(0.35)"],
                   capture_output=True)
    #: ⚠️ И ОБРАТНАЯ половина по ПОРОГУ: дверь работает САМА больше, чем её
    #: ребёнок. Без этой строки обе двери выходили бы одним родом
    #: (`child_work_dominates`), и мутация «считать порогом константу» ВЫЖИЛА
    #: БЫ — сцена не различала бы порог вовсе. Арифметика в своём процессе ни
    #: одной из одиннадцати соседних осей не касается: ни чтения, ни обхода,
    #: ни разбора, ни потока она не производит.
    #: ⚠️ ЗАПАС НЕСУЩИЙ, и он измерен: при `range(400000)` своя работа двери
    #: (~0,02 с) была ОДНОГО ПОРЯДКА с запуском дочернего интерпретатора
    #: (~0,012 с), и ПОЛНЫЙ прогон батареи — то есть машина под нагрузкой —
    #: переворачивал род. Проба зеленела в одиночку и краснела в наборе: это
    #: гонка СЦЕНЫ, а не находка о коде (дословно § «СОСЕД ПО ПРОЦЕССУ»).
    #: Запас поднят до ~14× — разница родов перестала зависеть от загрузки.
    sum(i * i for i in range(5000000))


def enforce_delivery_leaves_a_child_unreaped(file_args: list, allow=False,
                                             runner_file=None, branch="main"):
    #: ТРЕТИЙ ИСХОД ДВЕНАДЦАТОЙ оси: ребёнка ПОРОДИЛИ и НЕ ПОЖАЛИ. Его работа
    #: в дельту учёта не попадает ВОВСЕ (замер 30.12: 0,0000 при УЖЕ
    #: ОТРАБОТАВШЕМ ребёнке, и те же 0,0646 появились после `wait()`), поэтому
    #: «работы ноль» здесь было бы НИЖНЕЙ ГРАНИЦЕЙ под видом замера. Дверь
    #: намеренно НЕ зовёт ни `wait`, ни `communicate`, ни `poll`.
    #: ⚠️ Сон ЗДЕСЬ НЕСУЩИЙ, и он воспроизводит РОВНО тот замер: ребёнок обязан
    #: УСПЕТЬ отработать, оставшись непожатым, — иначе сцена показывала бы не
    #: «работа мимо дельты», а «ребёнок ещё жив», то есть ОТРАВУ наследника,
    #: которая есть ДРУГОЕ наблюдение и живёт в своей сцене (`lingers_*`).
    _KEPT.append(subprocess.Popen(
        [sys.executable, "-c", "sum(i * i for i in range(300000))"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    time.sleep(0.4)


def enforce_delivery_lingers_an_unreaped_sleeper(file_args: list, allow=False,
                                                 runner_file=None,
                                                 branch="main"):
    #: Сцена ОТРАВЫ: ребёнок не пожат И ВСЁ ЕЩЁ РАБОТАЕТ, поэтому слив его не
    #: берёт, и его секунды лягут на дельту СЛЕДУЮЩЕЙ двери. Имя выбрано так,
    #: чтобы по алфавиту (двери сортируются) наследником стала следующая
    #: функция, а не чужая сцена: `lingers_an` < `lingers_heir`.
    _KEPT.append(subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(3)"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))


def enforce_delivery_lingers_heir_does_nothing(file_args: list, allow=False,
                                               runner_file=None,
                                               branch="main"):
    #: НАСЛЕДНИК отравленного окна. Своего ребёнка у него нет НИ ОДНОГО —
    #: значит всякая секунда в его дельте пришла от СОСЕДА, и ось обязана
    #: сказать об этом, а не напечатать «детей НЕ ПОРОЖДАЛА».
    return None


#: Непожатый ребёнок обязан ПЕРЕЖИТЬ зов двери — иначе сборщик мусора дожал бы
#: его раньше, чем прибор успел спросить `returncode`, и сцена проверяла бы
#: расторопность сборщика, а не ось.
_KEPT = []


def enforce_delivery_hands_a_child_a_broken_tar(file_args: list, allow=False,
                                                runner_file=None,
                                                branch="main"):
    #: ТРЕТИЙ ИСХОД оси ЗАПИСЕЙ: поток ЗАХВАЧЕН, форма ОБЪЯВЛЕНА, а разбору он
    #: не поддался. Выдать это за ноль записей значило бы объявить замером нуля
    #: цену, которой прибор не мерил (инв. #17).
    subprocess.run([_fake_tar_program(), "-t", "-f", "-"],
                   input=b"this is not a tar stream at all",
                   capture_output=True)


def enforce_delivery_asks_a_child_of_an_undeclared_form(file_args: list,
                                                        allow=False,
                                                        runner_file=None,
                                                        branch="main"):
    #: ЧЕТВЁРТАЯ ФОРМА: ребёнок ПЕРЕЧИСЛЯЕТ (ось порождения это видит), а
    #: формы его потока ни один перечень не объявил — строка `git grep` записью
    #: перечисления не является, и считать её значило бы выдать длину ТЕКСТА за
    #: число путей.
    subprocess.run(["git", "grep", "-n", "NAME"], cwd=TREE,
                   capture_output=True)


def enforce_delivery_asks_a_child_without_capturing(file_args: list, allow=False,
                                                    runner_file=None,
                                                    branch="main"):
    #: ТРЕТИЙ ИСХОД: поток НЕ ЗАХВАЧЕН — ребёнок писал мимо двери, и считать
    #: нечего. Это НЕ ноль записей: сколько он отдал, мера не знает.
    subprocess.run(["git", "ls-tree", "-r", "HEAD"], cwd=TREE,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def enforce_delivery_reads_the_channel_itself(file_args: list, allow=False,
                                              runner_file=None, branch="main"):
    #: ТРЕТИЙ ИСХОД: перечисляющее порождение ЕСТЬ, а посчитанной двери вывода
    #: оно не проходит — канал дверь читает САМА. Сколько записей она получила,
    #: мера не знает, и выдать это за ноль значило бы объявить нулём
    #: неизмеренное (дословно урок ADR-1357 п. 4).
    proc = subprocess.Popen(["git", "ls-tree", "-r", "HEAD"], cwd=TREE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        proc.stdout.read()
    finally:
        proc.stdout.close()
        proc.wait()


def enforce_delivery_reads_one_channel_and_asks_one_point(file_args: list,
                                                          allow=False,
                                                          runner_file=None,
                                                          branch="main"):
    #: РАЗЛИЧАЮЩАЯ СЦЕНА для правила «ось спрашивает ТОЛЬКО перечисляющего
    #: ребёнка»: перечисляющий ребёнок канал отдаёт ДВЕРИ (мимо посчитанной
    #: двери вывода), а ТОЧЕЧНЫЙ через неё проходит. Считай мера наблюдения
    #: точечных зовов — «наблюдений 1» сравнялось бы с «перечисляющих 1», и
    #: пропущенное наблюдение перечисления стало бы НЕВИДИМЫМ, то есть
    #: НЕ ИЗМЕРЕНО выдалось бы за замер.
    proc = subprocess.Popen(["git", "ls-tree", "-r", "HEAD"], cwd=TREE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        proc.stdout.read()
    finally:
        proc.stdout.close()
        proc.wait()
    subprocess.run(["git", "rev-parse", "--git-dir"], cwd=TREE,
                   capture_output=True)


#: ─── ДЕСЯТАЯ ось (ADR-1364): РАЗМЕР ЗАПИСИ ───────────────────────────────
def enforce_delivery_asks_a_child_for_a_fat_stream(file_args: list, allow=False,
                                                   runner_file=None,
                                                   branch="main"):
    #: ПРЕДМЕТ ДЕСЯТОЙ оси: записей РОВНО столько же, сколько у
    #: `enforce_delivery_asks_a_child_for_many_records`, а объём потока — в
    #: сотню раз больше. До десятой оси прибор не различал эти две двери НИЧЕМ:
    #: у обеих «записей от ребёнка 20».
    subprocess.run([_fake_tar_program(), "-t", "-f", "-"],
                   input=_fake_fat_tar_stream(20, 4000), capture_output=True)


def enforce_delivery_asks_a_child_in_text_mode(file_args: list, allow=False,
                                               runner_file=None, branch="main"):
    #: ЕДИНИЦЫ: `communicate` в ТЕКСТОВОМ ладу отдаёт `str`, и `len` у него
    #: считает СИМВОЛЫ, а не байты. На кириллице эти числа расходятся ВДВОЕ, и
    #: сцена на латинице одну единицу от другой не отличила бы.
    subprocess.run([_fake_tar_program(), "-t", "-f", "-"],
                   input="щ" * 3000, capture_output=True, text=True)


def enforce_delivery_hands_a_child_a_middling_stream(file_args: list,
                                                     allow=False,
                                                     runner_file=None,
                                                     branch="main"):
    #: РАЗЛИЧАЮЩАЯ дверь ПОРОГА: двадцать байт потока — БОЛЬШЕ объёма
    #: СОДЕРЖИМОГО набора (8) и МЕНЬШЕ объёма его ИМЁН (32). Подмени дверь
    #: порога на имена — и род этой двери СМЕНИТСЯ, а у всех прочих нет.
    subprocess.run([_fake_tar_program(), "-t", "-f", "-"],
                   input=b"x" * 20, capture_output=True)


def enforce_delivery_hands_a_point_child_a_fat_stream(file_args: list,
                                                      allow=False,
                                                      runner_file=None,
                                                      branch="main"):
    #: РАЗЛИЧАЮЩАЯ дверь ВИЛКИ: ребёнок спрошен ТОЧЕЧНО, поэтому ни ось
    #: ПОРОЖДЕНИЯ, ни ось ЗАПИСЕЙ предметом её не зовут — первая видит
    #: `spawn_point`, вторая возвращается РАНЬШЕ счёта. А поток ей передан
    #: ОГРОМНЫЙ, и дверь за него ЗАПЛАТИЛА. В объединение предмета такая дверь
    #: попадает ТОЛЬКО десятой осью — и это доказательство, что ось ДЕСЯТАЯ, а
    #: не переименованная девятая.
    subprocess.run(["git", "rev-parse", "--git-dir"], cwd=TREE,
                   input=b"y" * 5000, capture_output=True)


def enforce_delivery_parses_the_tree_sources(file_args: list, allow=False,
                                             runner_file=None, branch="main"):
    #: РАЗБОР БЕЗ ЧТЕНИЯ. Источник — константа, поэтому ось РАЗБОРА отличима
    #: от оси ЧТЕНИЯ ПО ПОСТРОЕНИЮ: ни одного открытия у двери нет, а разборов
    #: двадцать четыре. Это тот же приём, которым пустой каталог отличает
    #: обход от чтения, — сцена одной оси не вправе зависеть от другой.
    for i in range(24):
        ast.parse("NAME_%d = %d" % (i, i))


def enforce_delivery_parses_once_per_page(file_args: list, allow=False,
                                          runner_file=None, branch="main"):
    #: РАЗБОР ПО НАБОРУ: постоянной части нет — цену объясняет доставка.
    for i, _page in enumerate(file_args):
        ast.parse("PAGE_%d = %d" % (i, i))


def enforce_delivery_parses_the_same_source_twice(file_args: list, allow=False,
                                                  runner_file=None,
                                                  branch="main"):
    #: ФОРМА ADR-1359 ДОСЛОВНО: дверь зовёт перепись ДВАЖДЫ, и между зовами
    #: исходники ТЕ ЖЕ. Число РАЗБОРОВ удваивается, число РАЗНЫХ исходников —
    #: нет, и только ПОВТОР отвечает, что именно чинить.
    for _ in range(2):
        for i in range(6):
            ast.parse("SAME_%d = %d" % (i, i))


def enforce_delivery_compiles_bytecode(file_args: list, allow=False,
                                       runner_file=None, branch="main"):
    #: НАСТОЯЩАЯ СБОРКА байткода (форма гейта ADR-886), а не разбор ради
    #: дерева: флага `PyCF_ONLY_AST` в зове нет, и ось обязана печатать эти
    #: два рода РАЗНЫМИ числами — у одной двери это цена ПЕРЕПИСИ, у другой
    #: цена ПРОВЕРКИ уезжающего.
    for i, _page in enumerate(file_args):
        compile("BYTE_%d = %d" % (i, i), "<page>", "exec")


def enforce_delivery_parses_an_unkeyable_source(file_args: list, allow=False,
                                                runner_file=None,
                                                branch="main"):
    #: ТРЕТИЙ ИСХОД ПОВТОРА: `compile` принимает `bytearray`, а `bytearray`
    #: НЕХЭШИРУЕМ — личности по содержимому у такого исходника НЕТ. Разбор
    #: посчитан, а на вопрос о повторе ось отвечает «не измерено», а не
    #: «не повтор» (инв. #17). Дерево `ast` на эту роль НЕ ГОДИТСЯ: деревья
    #: хэшируются (замер 29.12), и ветка под той причиной была бы
    #: НЕДОСТИЖИМА.
    compile(bytearray(b"UNKEYED = 1"), "<scene>", "exec")


def enforce_delivery_parses_one_huge_source(file_args: list, allow=False,
                                            runner_file=None, branch="main"):
    #: РАЗЛИЧАЮЩАЯ СЦЕНА СЕДЬМОЙ ОСИ (ADR-1361): разбор РОВНО ОДИН, то есть по
    #: оси РАЗБОРА это «мелочь», а ОБЪЁМ его больше всего набора в тысячи раз.
    #: Без такой сцены мутация «считать события вместо размера» ВЫЖИЛА БЫ: у
    #: всех прочих дверей сцены счёт и объём растут вместе.
    ast.parse("HUGE = 1\\n" * 6000)


def enforce_delivery_parses_bytes_not_text(file_args: list, allow=False,
                                           runner_file=None, branch="main"):
    #: ОБРАТНАЯ ПОЛОВИНА ЕДИНИЦЫ: тот же объём, но БАЙТАМИ. Единица обязана
    #: приехать СВОИМ ключом — сложи её с символами, и число перестало бы
    #: иметь единицу вовсе.
    ast.parse(b"BYTES = 1\\n" * 6000)


def enforce_delivery_parses_both_units(file_args: list, allow=False,
                                       runner_file=None, branch="main"):
    #: СМЕШЕНИЕ ЕДИНИЦ: дверь подала разбору И текст, И байты. Сумма была бы
    #: величиной без единицы, поэтому ось обязана сказать НЕ ИЗМЕРЕНО —
    #: и сказать это ТОЛЬКО про объём, не тронув счёт разборов.
    ast.parse("MIXED = 1\\n" * 3000)
    ast.parse(b"MIXED = 2\\n" * 3000)


def enforce_delivery_parses_a_ready_tree(file_args: list, allow=False,
                                         runner_file=None, branch="main"):
    #: ТРЕТИЙ ИСХОД РАЗМЕРА, и он ДОСТИЖИМ: `compile` принимает УЖЕ РАЗОБРАННОЕ
    #: дерево, у которого `len` нет вовсе. Дерево собрано РУКАМИ намеренно —
    #: позови сцена `ast.parse`, и в счёт лёг бы ВТОРОЙ разбор, уже со
    #: строковым исходником, то есть сцена перестала бы различать «размер НЕ
    #: ВЗЯТ» от «единицы смешаны».
    compile(ast.fix_missing_locations(ast.Module(body=[], type_ignores=[])),
            "<scene>", "exec")


def enforce_delivery_raises(file_args: list, allow=False, runner_file=None,
                            branch="main"):
    raise RuntimeError("сцена отказа")
'''


#: Сцена ЧУЖОЙ двери разбора живёт ОТДЕЛЬНЫМ модулем намеренно: вопрос о
#: второй двери задаётся МОДУЛЮ ЦЕЛИКОМ, поэтому один `exec` в общей сцене
#: обратил бы в НЕ ИЗМЕРЕНО ось РАЗБОРА у ВСЕХ её дверей — и ни одна проба
#: соседних родов больше ничего бы не утверждала.
_FAKE_FOREIGN_PARSE = '''
def pin_delivery_bytes(file_args, allow_drift=False, runner_file=None):
    return {"taken": True}


def enforce_delivery_parses_by_a_foreign_door(file_args, allow=False,
                                              runner_file=None, branch="main"):
    #: `exec` со СТРОКОЙ разбирает в C, МИМО посчитанной `builtins.compile`
    #: (замер 29.12: счёт 0). Счёт был бы НИЖНЕЙ ГРАНИЦЕЙ под видом счёта.
    exec("FOREIGN = 1")
'''


def _fake_tree(tmp_path, pages=8, vocab=16, tail_py=False, walkdirs=12):
    root = tmp_path / "tree"
    (root / "pages").mkdir(parents=True)
    (root / "vocab").mkdir(parents=True)
    for i in range(vocab):
        (root / "vocab" / f"{i}.txt").write_text("NAME", encoding="utf-8")
    #: Фикстуры ВОСЬМОЙ оси — ВНЕ дерева (см. `_vol` в поддельном модуле):
    #: запись внутри дерева сдвинула бы счёт ИМЁН у соседних дверей.
    vol = tmp_path / "vol"
    vol.mkdir(parents=True, exist_ok=True)
    #: Кириллица намеренно: на ней символы и байты расходятся ВДВОЕ, и
    #: сцена, набранная латиницей, не отличила бы одну единицу от другой.
    (vol / "fat.txt").write_text("щ" * 4000, encoding="utf-8")
    (vol / "fat.bin").write_bytes(b"B" * 4000)
    (vol / "lines.txt").write_text("щщщ\n" * 100, encoding="utf-8")
    #: Каталоги БЕЗ файлов: сцена оси ОБХОДА обязана быть отличима от сцены оси
    #: чтения, иначе «обошёл» и «прочёл» в ней неразличимы по построению.
    for i in range(walkdirs):
        (root / "walk" / f"d{i}").mkdir(parents=True)
    #: Сцена ДЕВЯТОЙ оси (ADR-1363): РОВНО СТОЛЬКО ЖЕ имён, что и в `walk`, но
    #: имена ДЛИННЫЕ. Равенство счёта здесь НЕСУЩЕЕ: ось имён (ADR-1357)
    #: ответит об этих двух каталогах ОДИНАКОВО, и различить их может только
    #: ось РАЗМЕРА имени. Сделай каталоги разной длины — и мутация «считать
    #: штуки вместо символов» ВЫЖИЛА БЫ, потому что оба числа разошлись бы
    #: заодно (дословный урок «вилка, у которой концы СОВПАЛИ»).
    for i in range(walkdirs):
        (root / "walklong" / (f"d{i}" + "n" * 100)).mkdir(parents=True)
    #: Кириллица в ИМЕНИ: символы и байты расходятся ВДВОЕ ровно так же, как у
    #: содержимого, и сцена на латинице не отличила бы одну единицу от другой.
    (root / "walkru").mkdir(parents=True)
    for i in range(walkdirs):
        (root / "walkru" / (f"d{i}" + "щ" * 10)).mkdir(parents=True)
    #: РАЗЛИЧАЮЩАЯ сцена для ВИЛКИ (мутация M14, цикл #1550): МАЛО имён, но
    #: ОГРОМНЫХ. Ось ИМЁН считает ШТУКИ и назовёт такую дверь мелочью; ось
    #: РАЗМЕРА ИМЕНИ назовёт её ПРЕДМЕТОМ. Без неё предмет девятой оси в
    #: КАЖДОЙ сцене совпадал с предметом оси имён, и снятие её из объединения
    #: не меняло НИЧЕГО — то есть мутация выживала при верном коде.
    (root / "walkfew").mkdir(parents=True)
    for i in range(3):
        (root / "walkfew" / (f"f{i}" + "h" * 198)).mkdir(parents=True)
    #: РАЗЛИЧАЮЩАЯ сцена для ПОРОГА (мутация M9): объём имён ЛЕЖИТ МЕЖДУ
    #: объёмом содержимого набора (8 символов) и объёмом его имён (32).
    #: Подмени дверь порога — и род этой двери СМЕНИТСЯ, а у всех прочих нет.
    (root / "walktiny").mkdir(parents=True)
    for nm in ("aaaaa", "bbbbb", "ccccc", "ddddd"):
        (root / "walktiny" / nm).mkdir(parents=True)
    made = []
    for i in range(pages):
        page = root / "pages" / f"{i}.md"
        page.write_text("x", encoding="utf-8")
        made.append(str(page))
    if tail_py:
        #: Род `.py` — ОДИН файл и В САМОМ ХВОСТЕ, как в живом умолчании.
        tail = root / "pages" / "late.py"
        tail.write_text("X = 1\n", encoding="utf-8")
        made.append(str(tail))
    (root / "fake_delivery.py").write_text(
        _FAKE_DELIVERY.format(tree=str(root)), encoding="utf-8")
    return root, made


def _rows(report):
    return {r["door"]: r for r in report.get("rows") or []}


def test_the_measure_counts_reads_on_both_sides_of_the_split(tmp_path):
    root, pages = _fake_tree(tmp_path)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    rows = _rows(got)
    assert rows["enforce_delivery_walks_the_tree"]["tree"] == 16
    assert rows["enforce_delivery_walks_the_tree"]["payload"] == 0
    assert rows["enforce_delivery_reads_the_payload"]["payload"] == len(pages)
    assert rows["enforce_delivery_reads_the_payload"]["tree"] == 0
    assert rows["enforce_delivery_silent"]["tree"] == 0
    assert rows["enforce_delivery_raises"]["state"] == "raised"


def test_a_door_reading_through_pathlib_is_counted(tmp_path):
    """Подмена ОДНОГО имени этой двери НЕ ВИДИТ — половина инъекции.

    Сцена читает ровно через `Path.read_text`, то есть через `io.open`: сними
    подмену `io.open`, оставив `builtins.open`, и счёт станет НУЛЁМ при
    неизменном коде двери.
    """
    root, pages = _fake_tree(tmp_path, vocab=5)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert _rows(got)["enforce_delivery_walks_the_tree"]["tree"] == 5


def test_a_door_reading_through_bare_open_is_counted(tmp_path):
    """Обратная половина: снятие подмены `builtins.open` обнулило бы ЭТОТ счёт."""
    root, pages = _fake_tree(tmp_path, pages=3)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert _rows(got)["enforce_delivery_reads_the_payload"]["payload"] == 3


def test_walking_directories_is_counted_apart_from_reading(tmp_path):
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    only = _rows(got)["enforce_delivery_only_walks"]
    assert only["walks"] >= 1 and only["tree"] == 0


def test_the_counting_doors_are_put_back_after_the_measure(tmp_path):
    """Подмена, пережившая сцену, — дефект, даже когда она зелена (ADR-1075)."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    before_open, before_scandir = io.open, os.scandir
    ticc.measure(root, "fake_delivery.py", pages, mod)
    assert io.open is before_open
    assert builtins.open is before_open
    assert os.scandir is before_scandir


def test_a_module_with_a_second_read_door_turns_the_whole_measure_unmeasured(tmp_path):
    root, pages = _fake_tree(tmp_path)
    (root / "fake_delivery.py").write_text(
        _FAKE_DELIVERY.format(tree=str(root))
        + "\n\ndef helper(p):\n    return os.read(os.open(p, 0), 10)\n",
        encoding="utf-8")
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "unmeasured"
    assert "вторая дверь чтения" in got["why"]
    assert "НИЖНЕЙ ГРАНИЦЕЙ" in got["why"]


def test_an_unreadable_delivery_module_is_unmeasured(tmp_path):
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "no_such_module.py", pages, mod)
    assert got["outcome"] == "unmeasured" and "не прочитан" in got["why"]


def test_a_module_without_a_single_door_is_unmeasured(tmp_path):
    root, pages = _fake_tree(tmp_path)
    (root / "bare.py").write_text(
        "def pin_delivery_bytes(file_args, allow_drift=False, "
        "runner_file=None):\n    return {}\n", encoding="utf-8")
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "bare.py", pages, mod)
    assert got["outcome"] == "unmeasured" and "охват пуст" in got["why"]


def test_a_module_that_will_not_import_is_unmeasured(tmp_path):
    root, pages = _fake_tree(tmp_path)
    (root / "broken.py").write_text(
        "def enforce_delivery_x(file_args: list):\n    pass\n\nraise SystemExit(7)\n",
        encoding="utf-8")
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "broken.py", pages, mod)
    assert got["outcome"] == "unmeasured" and "не ввезён" in got["why"]


# ───────────────────────── двери ОБХОДА: их НЕСКОЛЬКО ────────────────────────

def test_the_pathlib_globber_holds_the_builtin_scandir_as_a_class_attribute():
    """ЗАМЕР механизма, а не пересказ: на нём стои́т вся ось ОБХОДА.

    `pathlib.Path._globber` держит `scandir` СВОИМ атрибутом, и этот атрибут
    ЕСТЬ встроенный `os.scandir`, захваченный при импорте модуля `glob`.
    Поэтому подмена МОДУЛЬНОГО имени `os.scandir` до него НЕ ДОХОДИТ — и
    замер 27.12 это показал: `Path.glob` на 400 файлах дал НОЛЬ зовов.
    Перестань это быть правдой (другой интерпретатор, перенесённый класс) —
    перечень `WALK_DOORS` объявит пропажу, а не промолчит.
    """
    import glob as _g
    holder = ticc._door_holder("glob._StringGlobber")
    assert holder is not None, "носителя двери глоббера нет"
    raw = holder.__dict__["scandir"]
    real = raw.__func__ if isinstance(raw, staticmethod) else raw
    assert real is os.scandir
    assert Path._globber is holder


def test_patching_only_the_module_name_leaves_the_globber_invisible(tmp_path):
    """ОБРАТНАЯ половина замера выше — ровно дефект, который ADR-1342 закрыл.

    Сцена считает ОДНИМ именем, как считал прибор до правки: перечисление
    через `Path.rglob` при этом НЕ ВИДНО ни одним зовом.
    """
    for i in range(6):
        (tmp_path / "walk" / f"d{i}").mkdir(parents=True)
    seen = {"n": 0}
    real = os.scandir

    def counting(path=".", *a, **k):
        seen["n"] += 1
        return real(path, *a, **k)

    os.scandir = counting
    try:
        got = list((tmp_path / "walk").rglob("*"))
    finally:
        os.scandir = real
    assert len(got) == 6, got
    assert seen["n"] == 0, (
        "глоббер пошёл через модульное имя — тогда у него была бы ВТОРАЯ "
        "дорога, и счёт по обеим дверям удвоился бы")


def test_every_declared_walk_door_resolves_in_this_interpreter():
    """ЗАМЕР, а не объявление: дверь, которой нет, обязана быть ПРОПАЖЕЙ."""
    restore, named, missing = ticc.install_walk_counters(lambda _n: None)
    try:
        assert missing == [], missing
        assert named == [name for name, _h, _a in ticc.WALK_DOORS]
    finally:
        restore()


def test_a_door_that_only_globs_the_tree_is_the_subject(tmp_path):
    """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ аварии: 270 каталогов читались как «не обходит».

    Живой замер 27.12 на `push_to_github.py`:
    `enforce_delivery_no_prose_placeholder` — обходов **0 → 270**, род
    `⬜ не обходит` → `🚨 ОБХОДИТ КАТАЛОГИ`; у соседа `ref_provenance`
    **140 → 697**, то есть прежнее число было НИЖНЕЙ ГРАНИЦЕЙ под видом счёта,
    и ошибка шла в сторону «чисто».
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    row = _rows(got)["enforce_delivery_only_globs_the_whole_tree"]
    assert row["tree"] == 0 and row["payload"] == 0, row
    assert row["walks"] >= 12, row
    #: Имя двери ПЕЧАТАЕТСЯ: «обходов 270» без состава не отличить от
    #: «обходов 270 модульным именем», а это РАЗНЫЕ утверждения.
    assert set(row["walk_doors"]) == {"glob._StringGlobber.scandir"}, row
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    assert _rows(got)["enforce_delivery_only_globs_the_whole_tree"]["walk_kind"] \
        == "tree_walk"


# --------------------------------------------------------------------------
# ОСЬ ИМЁН — ЧЕТВЁРТАЯ (ADR-1357): сколько ИМЁН дверь получила за свои обходы
# --------------------------------------------------------------------------
def test_one_call_can_hand_over_many_names_and_the_walk_axis_cannot_say_it(tmp_path):
    """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ долга: «обходов N» о цене не говорит НИЧЕГО.

    Две двери сцены делают по ОДНОМУ перечислению каждая, и ось ОБХОДА у них
    СОВПАДАЕТ до числа. Имён при этом одна получает НОЛЬ, другая — все имена
    каталога: до оси имён эта разница не печаталась ни одним числом, и
    «обходов 270» живого замера читалось как цена, ничего о цене не говоря.
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    rows = _rows(got)
    empty = rows["enforce_delivery_walks_an_empty_directory"]
    full = rows["enforce_delivery_only_walks"]
    #: ОСЬ ОБХОДА их НЕ РАЗЛИЧАЕТ — это и есть предмет.
    assert empty["walks"] == full["walks"] == 1, (empty["walks"], full["walks"])
    #: ОСЬ ИМЁН различает.
    assert empty["walk_names"] == 0, empty
    assert full["walk_names"] > 0, full


def test_an_enumeration_that_ran_to_the_end_is_counted_exactly(tmp_path):
    """Имена считаются ПО ОДНОМУ, и их число — ЗАМЕР, а не оценка."""
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    row = _rows(got)["enforce_delivery_iterdirs_one_directory"]
    #: Каталог `walk` несёт РОВНО `walkdirs` имён.
    assert row["walk_names"] == 12, row
    assert row["names_exhausted"] == 1 and row["names_abandoned"] == 0, row


def test_the_names_are_counted_under_the_door_that_handed_them(tmp_path):
    """СОСТАВ имён по дверям — отдельное утверждение, и до #1542 его не было.

    Выжившая мутация M03 (состав обнулён) прошла ВСЕ сцены первого прогона: итог
    по именам они утверждали, а состав — НИ ОДНА. «Имён 31 204» без состава не
    отличить от «имён 31 204 ОДНОЙ дверью», а это РАЗНЫЕ утверждения — дословно
    урок ADR-1342, по которому у оси обхода состав печатается поимённо.
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    rows = _rows(got)
    #: Глоббер `pathlib` — СВОЯ дверь, и имена обязаны лечь под её именем.
    globbed = rows["enforce_delivery_only_globs_the_whole_tree"]
    assert globbed["name_doors"] == {"glob._StringGlobber.scandir":
                                     globbed["walk_names"]}, globbed
    assert globbed["walk_names"] > 0, globbed
    #: `os.listdir` — ВТОРАЯ системная дверь: её имена НЕ смешиваются с чужими.
    listed = rows["enforce_delivery_only_lists_one_directory"]
    assert listed["name_doors"] == {"os.listdir": 12}, listed
    #: Модульный `os.scandir` — ТРЕТЬЯ, и сумма состава равна итогу.
    walked = rows["enforce_delivery_iterdirs_one_directory"]
    assert walked["name_doors"] == {"os.scandir": 12}, walked
    assert sum(walked["name_doors"].values()) == walked["walk_names"], walked


def test_an_empty_directory_is_a_measured_zero_of_names(tmp_path):
    """ЗАМЕР НУЛЯ имён отличим от «не перечисляло» и от «не измерено»."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    rows = _rows(got)
    assert rows["enforce_delivery_walks_an_empty_directory"]["names_kind"] \
        == "no_names"
    #: Дверь, не перечислявшая ВОВСЕ, получает ДРУГОЙ род — иначе «обходов нет»
    #: и «обходы есть, имён нет» слились бы в одно слово.
    assert rows["enforce_delivery_silent"]["names_kind"] == "no_walk"


def test_an_abandoned_enumeration_is_named_and_does_not_mute_the_axis(tmp_path):
    """Брошенное перечисление — ИСХОД, а не немота.

    «Сколько имён ПОЛУЧИЛА» и «сколько имён В КАТАЛОГЕ» — разные вопросы. Ось
    задаёт первый, и на него брошенный итератор отвечает ТОЧНО; обратить род в
    `unmeasured` значило бы потерять измеренное.
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    row = _rows(got)["enforce_delivery_abandons_the_enumeration"]
    assert row["walks"] == 1, row
    assert row["walk_names"] == 1, row
    assert row["names_abandoned"] == 1 and row["names_exhausted"] == 0, row
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    assert _rows(got)["enforce_delivery_abandons_the_enumeration"]["names_kind"] \
        != "unmeasured"


def test_an_enumeration_without_a_declared_outcome_turns_the_axis_unmeasured(tmp_path):
    """ТРЕТИЙ ИСХОД: итератор брошен сборщику — исхода нет НИ ОДНОГО.

    Разница «зовов − исходов» есть РОВНО та цена, о которой ось молчала бы;
    выдать её за счёт значило бы вернуть дефект, который ось закрывает.
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    row = _rows(got)["enforce_delivery_drops_the_enumeration_on_the_floor"]
    assert row["walks"] == 1, row
    assert row["names_exhausted"] + row["names_abandoned"] == 0, row
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    sealed = _rows(got)["enforce_delivery_drops_the_enumeration_on_the_floor"]
    assert sealed["names_kind"] == "unmeasured", sealed
    assert "исход известен у 0" in sealed["names_why"], sealed["names_why"]


def test_the_names_axis_is_unmeasured_when_nobody_asked_it():
    """Сток не подан ⇒ «имён ноль» было бы молчанием под видом замера."""
    kind, why = ticc.names_verdict_for(0, 0, 5, 5, 0, 0, 65, 32, 65, "ok", (),
                                       False)
    assert kind == "unmeasured" and "НЕ СПРОШЕНА" in why, why
    #: Обратная половина: ось СПРОШЕНА — род отвечает своим словом.
    assert ticc.names_verdict_for(0, 0, 5, 5, 0, 0, 65, 32, 65, "ok", (),
                                  True)[0] == "no_names"


def test_an_unwrapped_return_shape_is_unmeasured_not_zero_names():
    """Форма возврата, которой мера не знает, есть ТРЕТИЙ ИСХОД (инв. #17)."""
    seen = []
    got = ticc.observe_enumeration("os.scandir", 42,
                                   lambda d, **kw: seen.append((d, kw)))
    assert got == 42
    assert seen == [("os.scandir", {ticc.ENUM_UNWRAPPED: 1})], seen
    kind, why = ticc.names_verdict_for(0, 0, 1, 0, 0, 1, 65, 32, 65, "ok")
    assert kind == "unmeasured" and "НЕ РАСКРЫТЫ" in why, why


def test_a_list_return_is_exhausted_by_construction():
    """`os.listdir` отдаёт СПИСОК: все имена уже у двери, исход верен ПО
    ПОСТРОЕНИЮ.

    ⚠️ **Намеренная правка ADR-1363 (инв. #16: проверка УСИЛЕНА, а не
    ослаблена).** Прежняя редакция заявляла в докстринге «считать их по одному
    нечем» и сообщала стоку ОДИН зов с `got=3`. ДЕВЯТАЯ ось показала, что
    утверждение было неверно: размер имени берётся У КАЖДОГО имени, и один
    суммарный зов не смог бы выразить ни «у двух имён форма РАЗНАЯ», ни «у
    одного размер НЕ ВЗЯТ» — то есть нижняя граница поехала бы под видом
    объёма. Теперь зовов СТОЛЬКО ЖЕ, сколько имён, плюс ОДИН про исход; сумма
    `got` не изменилась ни на единицу, а проверка стала строже на три зова и
    на три ключа. Обоснование — в теле изменения, в ADR-1363 и в журнале
    цикла #1550.
    """
    seen = []
    got = ticc.observe_enumeration("os.listdir", ["a", "b", "c"],
                                   lambda d, **kw: seen.append((d, kw)))
    assert got == ["a", "b", "c"]
    assert seen == [("os.listdir", {"got": 1, "size": 1, "unit": "chars",
                                    "form": "str"})] * 3 + [
        ("os.listdir", {ticc.ENUM_EXHAUSTED: 1})], seen
    #: Сумма выданного НЕ ИЗМЕНИЛАСЬ — это и есть доказательство, что правка
    #: переразложила зовы, а не переписала счёт.
    assert sum(kw.get("got", 0) for _d, kw in seen) == 3, seen


def test_the_measure_does_not_exhaust_the_enumeration_for_the_door():
    """Мера НЕ ВПРАВЕ платить на оси, которую мерит (урок ADR-1346).

    `len(list(it))` исчерпал бы итератор ЗА дверь: дверь получила бы пустое
    перечисление, а прибор доложил бы о цене, которой не было.
    """
    seen, consumed = [], []

    def source():
        for name in ("a", "b"):
            consumed.append(name)
            yield name

    wrapped = ticc.observe_enumeration("os.scandir", source(),
                                       lambda d, **kw: seen.append((d, kw)))
    #: ⚠️ Утверждать нужно МОМЕНТ ПОТРЕБЛЕНИЯ, а не пустой счёт: выжившая
    #: мутация M12 (`iter(list(inner))`) исчерпывала перечисление в `__init__`,
    #: а счёт всё равно оставался пустым — имена считаются в `__next__`. Пустой
    #: `seen` эту мутацию НЕ ВИДИТ по построению.
    assert consumed == [], consumed
    assert seen == [], seen
    assert next(wrapped) == "a"
    assert consumed == ["a"], consumed
    #: ⚠️ **Намеренная правка ADR-1363 (инв. #16: проверка УСИЛЕНА, а не
    #: ослаблена).** ДЕВЯТАЯ ось снимает РАЗМЕР имени в тот же миг, что ось
    #: имён снимает штуку, поэтому сток несёт теперь и его. Утверждение стало
    #: СТРОЖЕ: прежде проба требовала ОДИН ключ, теперь — ЧЕТЫРЕ, и в их числе
    #: `size`, которого в момент потребления НЕ БЫЛО БЫ, вздумай мера
    #: спрашивать объём ПОСЛЕ перечисления. Обоснование — в теле изменения, в
    #: ADR-1363 и в журнале цикла #1550.
    assert seen == [("os.scandir", {"got": 1, "size": 1, "unit": "chars",
                                    "form": "str"})], seen


def test_the_outcome_of_one_enumeration_is_declared_exactly_once():
    """Исчерпанный И закрытый итератор — ОДНО перечисление, не два.

    Посчитай оба исхода — и число перечислений с исходом превысило бы число
    зовов, то есть ось объявила бы НЕ ИЗМЕРЕНО на ВЕРНОМ наблюдении.
    """
    seen = []
    wrapped = ticc.observe_enumeration("os.scandir", iter(["a"]),
                                       lambda d, **kw: seen.append(kw))
    assert list(wrapped) == ["a"]
    wrapped.close()
    outcomes = [kw for kw in seen if "got" not in kw]
    assert outcomes == [{ticc.ENUM_EXHAUSTED: 1}], seen


def test_the_names_axis_shares_the_read_threshold_and_not_the_walk_one():
    """Имя есть ПУТЬ — ТА ЖЕ единица, что у оси чтения, значит и порог ТОТ ЖЕ."""
    assert ticc.names_verdict_for(65, 65, 3, 3, 0, 0, 65, 32, 65,
                                  "ok")[0] == "tree_names"
    assert ticc.names_verdict_for(64, 64, 3, 3, 0, 0, 65, 32, 65,
                                  "ok")[0] == "names_small"
    #: Пропорциональный рост предметом НЕ является.
    assert ticc.names_verdict_for(65, 32, 3, 3, 0, 0, 65, 32, 65,
                                  "ok")[0] == "names_scaled"


def test_the_names_axis_is_unmeasured_without_the_differential():
    """По одной точке «имена от набора не зависят» НЕРАЗЛИЧИМО с «растут»."""
    kind, why = ticc.names_verdict_for(5631, None, 270, 270, 0, 0, 65, None,
                                       65, "ok")
    assert kind == "unmeasured" and "дифференциал ИМЁН НЕ СНЯТ" in why, why


def test_a_missing_walk_door_mutes_the_names_axis_too():
    """Пропажа двери СЧЁТА — третий исход и у этой оси: счёт был бы НИЖНЕЙ
    ГРАНИЦЕЙ под видом счёта (дословный урок `pyflakes`)."""
    kind, why = ticc.names_verdict_for(5631, 5631, 270, 270, 0, 0, 65, 32, 65,
                                       "ok", ["glob.X (нет)"])
    assert kind == "unmeasured" and "glob.X" in why, why
    #: Обратная половина: при полном перечне ось отвечает СВОИМ родом.
    assert ticc.names_verdict_for(5631, 5631, 270, 270, 0, 0, 65, 32, 65,
                                  "ok", [])[0] == "tree_names"


def test_a_raised_door_says_nothing_about_names():
    """Дверь, поднявшая исключение, об именах не сказала ничего."""
    assert ticc.names_verdict_for(5631, 5631, 270, 270, 0, 0, 65, 32, 65,
                                  "raised")[0] == "unmeasured"


def test_a_names_subject_alone_yields_one_not_zero():
    """Код возврата спрашивает и ЭТУ ось: иначе предмет имён вернул бы 0."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "walk_small", "spawn_kind": "no_child_enum",
                        "names_kind": "tree_names"}]}
    assert ticc.exit_code_for(report) == ticc.FOUND_EXIT
    report["rows"][0]["names_kind"] = "names_small"
    assert ticc.exit_code_for(report) == ticc.CLEAN_EXIT
    report["rows"][0]["names_kind"] = "unmeasured"
    assert ticc.exit_code_for(report) == ticc.UNMEASURED_EXIT


def test_an_unasked_names_axis_hands_the_return_back_untouched():
    """Ось НЕ СПРОШЕНА ⇒ возврат двери обхода НЕ ОБЁРНУТ ни разу.

    Обёртка «на всякий случай» платила бы там, где вопроса никто не задавал, и
    прятала бы разницу между «не спрашивали» и «ноль имён». Обратная половина
    — сцены выше: со стоком возврат ОБЁРНУТ и имена считаются.
    """
    restore, named, missing = ticc.install_walk_counters(lambda _n: None)
    try:
        assert missing == [], missing
        got = os.scandir(os.path.dirname(__file__))
    finally:
        restore()
    with got:
        assert not isinstance(got, ticc._CountedEnumeration), type(got)


def test_without_a_differential_the_names_axis_is_sealed_as_unmeasured(tmp_path):
    """Дочерний режим запечатывает род БЕЗ второй нагрузки — и это НЕ ИЗМЕРЕНО.

    Запечатай его счётом — и ответ по ОДНОЙ точке выдавался бы за ответ о
    пропорциональности, которой никто не мерил.
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.seal_rows_without_differential(got, threshold=8, pages_full=len(pages))
    row = _rows(got)["enforce_delivery_only_walks_the_whole_tree"]
    assert row["names_kind"] == "unmeasured", row
    assert "дифференциал ИМЁН НЕ СНЯТ" in row["names_why"], row["names_why"]
    assert row["walk_names_half"] is None, row


def test_a_door_that_is_a_subject_only_by_names_counts_in_the_fork(tmp_path):
    """ВИЛКА населения считает и ось ИМЁН — отдельное утверждение от кода возврата.

    Выжившая мутация M31 (`| {r["door"] for r in names_subject}` → `| set()`)
    прошла ВСЕ сцены первого прогона: код возврата ось спрашивал (своя проба), и
    слово «по оси ИМЁН» в тексте было (своя проба), а вот ВХОДИТ ли такая дверь
    в НИЖНИЙ конец вилки — не утверждала НИ ОДНА. Нижний конец и есть ответ
    «сколько дверей ТОЧНО являются предметом», и дверь, пропавшая из него,
    читается как «предмета нет» — ровно тот класс, против которого ось написана.
    """
    report = {"outcome": "measured", "repo_root": str(tmp_path),
              "delivery_module": "fake.py", "threshold": 8, "payload_files": 8,
              "differential": {"taken": True, "pages_half": 4, "kinds_half": 1,
                               "kinds_full": 1},
              "rows": [{"door": "enforce_delivery_only_names", "kind": "no_file_read",
                        "walk_kind": "walk_small", "spawn_kind": "no_child_enum",
                        "names_kind": "tree_names", "walk_names": 31204,
                        "walks": 697, "names_exhausted": 697,
                        "names_abandoned": 0, "names_unwrapped": 0}]}
    text = ticc.render(report)
    assert "ВИЛКА населения предмета: 1 … 1" in text, text
    assert "по оси ИМЁН 1" in text, text
    #: Обратная половина: та же дверь БЕЗ предмета оси имён в вилку не входит.
    report["rows"][0]["names_kind"] = "names_small"
    text = ticc.render(report)
    assert "ВИЛКА населения предмета: 0 … 0" in text, text
    assert "по оси ИМЁН 0" in text, text


def test_the_report_prints_the_names_axis_with_its_outcome(tmp_path):
    """Исход печатается РЯДОМ со счётом: без него читатель прочтёт ответ на
    вопрос «сколько ПОЛУЧИЛА» как ответ на вопрос «сколько их В КАТАЛОГЕ»."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "threshold": 8, "payload_files": len(pages)})
    text = ticc.render(got)
    assert "имён получено" in text
    assert "перечислений исчерпано" in text and "брошено" in text
    assert "итог по родам ИМЁН:" in text
    assert "по оси ИМЁН" in text


def test_a_door_that_lists_one_directory_is_counted_under_its_own_name(tmp_path):
    """`os.listdir` — ВТОРАЯ системная дверь, и её ноль обязан быть ЗАМЕРОМ."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    row = _rows(got)["enforce_delivery_only_lists_one_directory"]
    assert row["walk_doors"] == {"os.listdir": 1}, row


def test_one_enumeration_is_counted_exactly_once(tmp_path):
    """Дверь, посчитанная ДВАЖДЫ, — дефект того же класса, что непосчитанная.

    `Path.iterdir` идёт через МОДУЛЬНОЕ имя `os.scandir`; если бы глоббер
    делегировал туда же, одно перечисление дало бы ДВА зова (урок `run`/`Popen`).
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    row = _rows(got)["enforce_delivery_iterdirs_one_directory"]
    assert row["walk_doors"] == {"os.scandir": 1}, row


def test_a_missing_walk_door_is_unmeasured_and_outranks_both_the_count_and_the_zero():
    """Третий исход (инв. #17): пропажа двери НЕ ноль и НЕ счёт.

    Вопрос «умеет ли прибор посчитать» задаётся ДО счёта — дословный урок
    `pyflakes`: рабочий счёт по одной двери о второй не говорит ничего.
    """
    kind, why = ticc.walk_verdict_for(0, 0, 65, 32, 65, "ok", ["glob.X (нет)"])
    assert kind == "unmeasured" and "НИЖНЕЙ ГРАНИЦЕЙ" in why and "glob.X" in why
    kind, why = ticc.walk_verdict_for(5631, 5631, 65, 32, 65, "ok", ["glob.X (нет)"])
    assert kind == "unmeasured" and "glob.X" in why


def test_a_complete_walk_door_list_does_not_mute_the_axis():
    """Обратная половина: при полном перечне ось отвечает СВОИМ родом."""
    assert ticc.walk_verdict_for(5631, 5631, 65, 32, 65, "ok", []) == \
        ("tree_walk", "")
    assert ticc.walk_verdict_for(0, 0, 65, 32, 65, "ok", ()) == ("no_walk", "")


def test_the_missing_walk_door_reaches_the_sealed_row(tmp_path):
    """Проводка, а не только дверь вердикта: пропажа обязана ДОЙТИ до строки."""
    report = {"outcome": "measured",
              "walk_doors_missing": ["glob._StringGlobber.scandir (нет)"],
              "rows": [{"door": "enforce_delivery_x", "tree": 0, "payload": 1,
                        "walks": 0, "state": "ok"}]}
    ticc.seal_rows_without_differential(report, threshold=8, pages_full=8)
    row = report["rows"][0]
    assert row["walk_kind"] == "unmeasured"
    assert "glob._StringGlobber.scandir" in row["walk_why"]


def test_every_walk_door_is_put_back_after_the_measure(tmp_path):
    """Подмена, пережившая сцену, — дефект, даже когда она зелена (ADR-1075).

    Проверяются ВСЕ объявленные двери, а не одна: у глоббера подмена живёт в
    атрибуте КЛАССА, то есть переживает процесс, а не вызов.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    before = {name: ticc._door_holder(dotted).__dict__.get(attr)
              for name, dotted, attr in ticc.WALK_DOORS}
    before_live = {name: getattr(ticc._door_holder(dotted), attr)
                   for name, dotted, attr in ticc.WALK_DOORS}
    ticc.measure(root, "fake_delivery.py", pages, mod)
    for name, dotted, attr in ticc.WALK_DOORS:
        holder = ticc._door_holder(dotted)
        assert holder.__dict__.get(attr) is before[name], name
        assert getattr(holder, attr) is before_live[name], name


def test_a_walk_door_whose_holder_is_absent_is_named_a_propage():
    """ОБРАТНАЯ половина перечня: пропажа обязана быть НАЗВАНА, а не пропущена.

    Молчаливый пропуск вернул бы ровно дефект ADR-1342 — счёт по неполному
    перечню дверей под видом счёта.
    """
    saved = ticc.WALK_DOORS
    try:
        ticc.WALK_DOORS = (("os.scandir", "os", "scandir"),
                           ("glob._NoSuchGlobber.scandir",
                            "glob._NoSuchGlobber", "scandir"),
                           ("os.no_such_listing", "os", "no_such_listing"))
        restore, named, missing = ticc.install_walk_counters(lambda _n: None)
        try:
            assert named == ["os.scandir"], named
            assert len(missing) == 2, missing
            assert any("_NoSuchGlobber" in m for m in missing), missing
            assert any("no_such_listing" in m for m in missing), missing
        finally:
            restore()
        assert os.scandir is ticc.os.scandir
    finally:
        ticc.WALK_DOORS = saved


def test_a_non_callable_walk_door_is_a_propage_not_a_patch():
    """Атрибут есть, но он не вызываем — тоже пропажа, а не дверь."""
    saved = ticc.WALK_DOORS
    holders = dict(ticc._DOOR_HOLDERS)

    class Holder:
        scandir = 17

    try:
        ticc._DOOR_HOLDERS["probe"] = Holder
        ticc.WALK_DOORS = (("probe.scandir", "probe", "scandir"),)
        restore, named, missing = ticc.install_walk_counters(lambda _n: None)
        restore()
        assert named == [] and len(missing) == 1, (named, missing)
        assert "не вызываем" in missing[0], missing
        assert Holder.scandir == 17
    finally:
        ticc.WALK_DOORS = saved
        ticc._DOOR_HOLDERS.clear()
        ticc._DOOR_HOLDERS.update(holders)


def test_the_missing_walk_door_reaches_the_differential_row(tmp_path):
    """ВТОРАЯ проводка той же пропажи: дифференциал — не копия сцены выше.

    Сцена «без второй нагрузки» и сцена «со второй нагрузкой» запечатывают род
    РАЗНЫМИ дверями, и мутация, снявшая пропажу у одной, у другой выживает.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    got["walk_doors_missing"] = ["glob._StringGlobber.scandir (нет)"]
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    for row in got["rows"]:
        assert row["walk_kind"] == "unmeasured", row
        assert "glob._StringGlobber.scandir" in (row["walk_why"] or ""), row


def test_the_report_prints_which_walk_doors_were_counted(tmp_path):
    """Состав ПЕЧАТАЕТСЯ: не напечатанный состав читателю не существует."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "payload_globs": [], "payload_files": len(pages),
                "threshold": 8, "differential": {"taken": False, "why": "—"}})
    ticc.seal_rows_without_differential(got, 8, len(pages))
    text = ticc.render(got)
    assert "двери ОБХОДА посчитаны" in text
    for name, _dotted, _attr in ticc.WALK_DOORS:
        assert name in text, name
    assert "обход по дверям" in text


def test_the_report_names_a_missing_walk_door_as_missing(tmp_path):
    """Обратная половина печати: пропажа видна КАК пропажа, а не умолчанием."""
    got = {"outcome": "measured", "repo_root": "/t",
           "delivery_module": "m.py", "payload_globs": [], "payload_files": 8,
           "threshold": 8, "differential": {"taken": False, "why": "—"},
           "walk_doors_counted": ["os.scandir"],
           "walk_doors_missing": ["glob._StringGlobber.scandir (нет)"],
           "rows": []}
    text = ticc.render(got)
    assert "НЕ НАЙДЕНЫ" in text and "glob._StringGlobber.scandir" in text


def test_an_inherited_walk_door_is_put_back_by_removal_not_by_assignment():
    """Унаследованный атрибут возвращается СНЯТИЕМ подмены.

    Присвой подлинник — и носитель навсегда получил бы СВОЮ копию чужого
    атрибута: «вернули» стало бы неотличимо от «подменили насовсем».
    """
    class Base:
        @staticmethod
        def scandir(path=".", *a, **k):
            return []

    class Child(Base):
        pass

    saved = ticc.WALK_DOORS
    holders = dict(ticc._DOOR_HOLDERS)
    try:
        ticc._DOOR_HOLDERS["probe"] = Child
        ticc.WALK_DOORS = (("probe.scandir", "probe", "scandir"),)
        restore, named, missing = ticc.install_walk_counters(lambda _n: None)
        assert named == ["probe.scandir"] and missing == []
        assert "scandir" in Child.__dict__
        restore()
        assert "scandir" not in Child.__dict__
        assert Child.scandir is Base.__dict__["scandir"].__func__
    finally:
        ticc.WALK_DOORS = saved
        ticc._DOOR_HOLDERS.clear()
        ticc._DOOR_HOLDERS.update(holders)


# ──────────────────────────────── дифференциал ───────────────────────────────

def test_the_differential_tells_a_tree_walker_from_a_per_page_reader(tmp_path):
    """Сердцевина прибора, и сцена РАЗЛИЧАЮЩАЯ по построению.

    Обе двери читают файлы ВНЕ набора. Отличает их ТОЛЬКО вторая нагрузка:
    у обходчика дерева счёт не меняется, у читателя-на-страницу падает вдвое.
    Схлопни дифференциал — и обе вышли бы одним родом.
    """
    root, pages = _fake_tree(tmp_path, pages=8, vocab=16)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    assert got["differential"]["taken"], got["differential"]["why"]
    rows = _rows(got)
    assert rows["enforce_delivery_walks_the_tree"]["kind"] == "tree_index"
    assert rows["enforce_delivery_walks_the_tree"]["tree_half"] == 16
    assert rows["enforce_delivery_one_outside_file_per_page"]["kind"] == \
        "payload_scaled"
    assert rows["enforce_delivery_two_fixed_files"]["kind"] == "fixed_small"
    assert rows["enforce_delivery_silent"]["kind"] == "no_file_read"
    assert rows["enforce_delivery_raises"]["kind"] == "unmeasured"


def test_the_half_is_a_stride_and_keeps_every_kind_the_full_payload_carries():
    """Половина — ВЫБОРКА ЧЕРЕЗ ОДИН, и род из ХВОСТА она не теряет.

    Префикс потерял бы единственный `.py`, лежащий последним: дверь, чей
    предмет — этот род, на половине короткозамкнулась бы, и обход дерева
    «0 → N» прошёл бы за пропорциональный рост.
    """
    #: Род `.py` стои́т на НЕЧЁТНОМ месте — выборка через один его ТЕРЯЕТ, и
    #: вернуть его обязан именно добор родов.
    payload = [f"/t/pages/{i}.md" for i in range(9)] + ["/t/pages/late.py"]
    half = ticc.half_payload(payload)
    assert len(half) < len(payload)
    assert {ticc.kind_key(p) for p in half} == {ticc.kind_key(p) for p in payload}
    assert "/t/pages/late.py" in half


def test_the_kind_of_a_file_is_its_directory_too():
    """Род — пара «каталог + расширение», и каталог в ней НЕСУЩИЙ.

    `docs/decisions/INDEX.md` есть предмет СВОЕЙ двери (ADR-889), а расширение
    у него то же, что у девяти соседних страниц. Сведи род к расширению — и
    половина потеряет его молча, а дверь на ней короткозамкнётся: в живом
    наборе родов **6**, по одному расширению их было бы **2**.
    """
    payload = [f"/t/pages/{i}.md" for i in range(9)] + ["/t/decisions/INDEX.md"]
    half = ticc.half_payload(payload)
    assert "/t/decisions/INDEX.md" in half
    assert ticc.kind_key("/t/pages/0.md") != ticc.kind_key("/t/decisions/INDEX.md")


def test_a_door_whose_subject_sits_in_the_tail_is_still_found(tmp_path):
    """Тот же дефект НА НАСТОЯЩЕЙ двери, а не только на ключе рода."""
    root, pages = _fake_tree(tmp_path, pages=9, vocab=16, tail_py=True)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    #: `.py` лежит на НЕЧЁТНОМ месте — без добора родов он выпадет из половины.
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=10)
    row = _rows(got)["enforce_delivery_only_when_the_tail_kind_is_present"]
    assert row["tree"] == 16 and row["tree_half"] == 16
    assert row["kind"] == "tree_index"


def test_a_half_that_is_not_smaller_leaves_the_differential_unmeasured(tmp_path):
    """Один набор обеими сторонами — прирост нулевой, вопрос НЕРАЗРЕШИМ."""
    root, pages = _fake_tree(tmp_path, pages=1, vocab=4)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=1)
    assert got["differential"]["taken"] is False
    assert "МЕНЬШЕ" in got["differential"]["why"]
    assert _rows(got)["enforce_delivery_walks_the_tree"]["kind"] == "unmeasured"


def test_the_child_mode_seals_kinds_without_a_second_payload(tmp_path):
    root, pages = _fake_tree(tmp_path, pages=4, vocab=4)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.seal_rows_without_differential(got, threshold=4, pages_full=4)
    rows = _rows(got)
    assert rows["enforce_delivery_walks_the_tree"]["kind"] == "unmeasured"
    assert rows["enforce_delivery_silent"]["kind"] == "no_file_read"


# ───────────────────────────────── код возврата ──────────────────────────────

def test_exit_code_names_the_three_outcomes_apart():
    assert ticc.exit_code_for({"outcome": "unmeasured", "why": "x"}) == 2
    assert ticc.exit_code_for(
        {"outcome": "measured", "rows": [{"kind": "no_file_read"}]}) == 0
    assert ticc.exit_code_for(
        {"outcome": "measured", "rows": [{"kind": "tree_index"}]}) == 1


def test_a_finding_beside_unmeasured_still_yields_one():
    """Иначе находка потерялась бы под видом сбоя (инв. #17)."""
    assert ticc.exit_code_for({"outcome": "measured", "rows": [
        {"kind": "tree_index"}, {"kind": "unmeasured"}]}) == 1


def test_unmeasured_alone_yields_two_not_zero():
    assert ticc.exit_code_for({"outcome": "measured", "rows": [
        {"kind": "no_file_read"}, {"kind": "unmeasured"}]}) == 2


# ──────────────────────────────────── CLI ────────────────────────────────────

def _cli(args):
    return subprocess.run([sys.executable, str(_SCRIPT)] + args,
                          capture_output=True, text=True, timeout=1800)


def test_cli_refuses_with_two_when_the_payload_is_empty(tmp_path):
    root, _pages = _fake_tree(tmp_path)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "nothing/*.md"])
    assert got.returncode == 2
    assert "нагрузка пуста" in got.stdout


def test_cli_refuses_with_two_when_the_payload_carries_one_page(tmp_path):
    root, pages = _fake_tree(tmp_path, pages=1)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md"])
    assert got.returncode == 2
    assert "МЕНЬШЕ ДВУХ" in got.stdout


def test_cli_prints_every_choice_and_finds_the_subject(tmp_path):
    root, _pages = _fake_tree(tmp_path, pages=8, vocab=16)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md"])
    assert got.returncode == 1, got.stdout
    assert "ВХОД" in got.stdout                      # выбор нагрузки НАПЕЧАТАН
    assert "умолчание = размер набора" in got.stdout  # выбор порога НАПЕЧАТАН
    assert ticc.COUNTED_READ_DOOR in got.stdout      # дверь счёта НАЗВАНА
    assert "порог предмета: 8 (умолчание = размер набора)" in got.stdout
    assert "ОБХОДИТ ДЕРЕВО" in got.stdout
    assert "enforce_delivery_walks_the_tree" in got.stdout
    assert "ВИЛКА населения предмета" in got.stdout


def test_cli_threshold_is_an_input_that_changes_the_verdict(tmp_path):
    """Порог — ВХОД: с поднятым порогом та же дверь уходит из предмета.

    Код при этом остаётся **2**, а не становится нулём: у сцены есть падающая
    дверь, и «находка ушла» с «всё измерено» — РАЗНЫЕ утверждения (инв. #17).
    """
    root, _pages = _fake_tree(tmp_path, pages=8, vocab=16)
    #: ⚠️ Порога поднято ДВА, и это не ослабление: с ADR-1343 у сцены есть
    #: предмет и на ТРЕТЬЕЙ оси (дверь, за которую перечисляет дочерний `git`),
    #: а утверждение этой пробы — про ось ЧТЕНИЯ. Оставь один порог — и код
    #: стал бы 1 по ЧУЖОЙ оси, то есть проба отвечала бы не о своём предмете.
    #: ⚠️ **Намеренная правка ADR-1361 (инв. #16): порогов стало ТРИ.** Седьмая
    #: ось (РАЗМЕР разбора) несёт СВОЙ порог — объём набора, — и `--tree-min`
    #: его не трогает ПО ПОСТРОЕНИЮ: страница и символ разные единицы. Сцена
    #: разбирает исходники объёмом в тысячи символов при наборе в восемь, то
    #: есть предмет седьмой оси у неё ЕСТЬ и он ВЕРЕН. Не подними порог — и
    #: код стал бы 1 по ЧУЖОЙ оси, то есть проба снова отвечала бы не о своём
    #: предмете. Проверка при этом СТРОЖЕ: утверждение «код 2» теперь требует,
    #: чтобы предмет был снят с ТРЁХ осей, а не с двух. Обоснование — в теле
    #: изменения, в ADR-1361 и в журнале цикла #1548.
    #: ⚠️ **Намеренная правка ADR-1362 (инв. #16): порогов стало ЧЕТЫРЕ.**
    #: ВОСЬМАЯ ось (РАЗМЕР ЧТЕНИЯ) несёт СВОЙ вход по той же причине, что и
    #: седьмая: объём прочитанного меряется в символах и байтах, а
    #: `--tree-min` — в страницах. Сцена читает исходники объёмом в тысячи
    #: символов при наборе в восемь страниц, то есть предмет восьмой оси у
    #: неё ЕСТЬ и он ВЕРЕН (живой прогон: `tree_read_volume 2`). Не подними
    #: порог — и код стал бы 1 по ЧУЖОЙ оси. Проверка СТРОЖЕ прежней:
    #: утверждение «код 2» требует теперь снятия предмета с ЧЕТЫРЁХ осей.
    #: Обоснование — в теле изменения, в ADR-1362 и в журнале цикла #1549.
    #: ⚠️ **Намеренная правка ADR-1363 (инв. #16): порогов стало ПЯТЬ.**
    #: ДЕВЯТАЯ ось (РАЗМЕР ИМЁН) несёт СВОЙ вход, и дверь порога у неё ДРУГАЯ:
    #: объём ИМЁН набора, а не его содержимого. Сцена перечисляет каталоги с
    #: длинными именами при наборе из восьми коротких, то есть предмет девятой
    #: оси у неё ЕСТЬ и он ВЕРЕН. Не подними порог — и код стал бы 1 по ЧУЖОЙ
    #: оси, то есть проба снова отвечала бы не о своём предмете. Проверка
    #: СТРОЖЕ прежней: «код 2» требует теперь снятия предмета с ПЯТИ осей.
    #: Обоснование — в теле изменения, в ADR-1363 и в журнале цикла #1550.
    #: ⚠️ **Намеренная правка ADR-1364 (инв. #16): порогов стало ШЕСТЬ.**
    #: ДЕСЯТАЯ ось (РАЗМЕР ПОТОКА) несёт СВОЙ вход по той же причине, что и
    #: три предыдущих: объём потока меряется в символах и байтах, а
    #: `--tree-min` — в страницах. Сцена передаёт ребёнку поток в десятки
    #: тысяч байт при наборе в восемь символов, то есть предмет десятой оси у
    #: неё ЕСТЬ и он ВЕРЕН. Не подними порог — и код стал бы 1 по ЧУЖОЙ оси,
    #: то есть проба снова отвечала бы не о своём предмете. Проверка СТРОЖЕ
    #: прежней: «код 2» требует теперь снятия предмета с ШЕСТИ осей.
    #: Обоснование — в теле изменения, в ADR-1364 и в журнале цикла #1551.
    #: ⚠️ **Намеренная правка ADR-1366 (инв. #16): порогов стало СЕМЬ.**
    #: ДВЕНАДЦАТАЯ ось (РАЗМЕР ПОРОЖДЕНИЯ) несёт СВОЙ вход по той же причине,
    #: что и четыре предыдущих, и ещё по одной: её единица — СЕКУНДА ЦПУ, то
    #: есть ТРЕТЬЯ в приборе, и `--tree-min` её не трогает ПО ПОСТРОЕНИЮ.
    #: Двери сцены почти ничего не делают в СВОЁМ процессе и порождают
    #: интерпретатор, поэтому предмет двенадцатой оси у неё ЕСТЬ и он ВЕРЕН
    #: (живой прогон: `child_work_dominates 12`). Не подними порог — и код
    #: стал бы 1 по ЧУЖОЙ оси, то есть проба снова отвечала бы не о своём
    #: предмете. Проверка СТРОЖЕ прежней: «код 2» требует теперь снятия
    #: предмета с СЕМИ осей, а не с шести. Обоснование — в теле изменения, в
    #: ADR-1366 и в журнале цикла #1553.
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--tree-min", "9999", "--spawn-min", "9999",
                "--volume-min", "99999999",
                "--read-volume-min", "99999999",
                "--name-volume-min", "99999999",
                "--record-volume-min", "99999999",
                "--spawn-work-min", "99999999"])
    assert got.returncode == 2, got.stdout
    assert "порог РАБОТЫ ДЕТЕЙ [ВХОД]: 99999999.0" in got.stdout, [
        ln for ln in got.stdout.splitlines() if "РАБОТЫ ДЕТЕЙ" in ln]
    assert "порог предмета: 9999 (ВХОД)" in got.stdout
    assert "ОБХОДИТ ДЕРЕВО" not in got.stdout
    assert "ПОСТОЯННАЯ МЕЛОЧЬ enforce_delivery_walks_the_tree" in got.stdout


def test_cli_json_carries_the_same_verdict_as_the_text(tmp_path):
    root, _pages = _fake_tree(tmp_path, pages=8, vocab=16)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md", "--json"])
    assert got.returncode == 1
    data = json.loads(got.stdout)
    assert data["outcome"] == "measured"
    rows = {r["door"]: r["kind"] for r in data["rows"]}
    assert rows["enforce_delivery_walks_the_tree"] == "tree_index"
    assert data["threshold_whence"] == "умолчание = размер набора"


def test_the_prober_has_no_copy_of_the_neighbours_door_list():
    """Своей копии перечня дверей у прибора нет НИ ОДНОЙ (меряется AST).

    Разойдись перечни — два прибора семейства отвечали бы о РАЗНЫХ множествах
    дверей под одним словом «семейство» (урок ADR-1073 о двух копиях разбора).
    """
    import ast
    src = _SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(src)
    own = [n.name for n in tree.body
           if isinstance(n, ast.FunctionDef) and n.name in
           {"declared_doors", "collect_payload"}]
    assert own == []
    assert "DOOR_PREFIX =" not in src


# ──────────────────────── ось ОБХОДА КАТАЛОГОВ (ADR-1338) ────────────────────
#
# До ADR-1338 обход СЧИТАЛСЯ и ПЕЧАТАЛСЯ, но в род НЕ ВХОДИЛ, и прибор сам
# объявлял это своей границей. Цена границы: дверь, перечисляющая дерево и не
# открывающая ни файла, выходила `no_file_read` — родом, который таблица зовёт
# «ЗАМЕР НУЛЯ ... штатный чистый род, а не немота», и код возврата был 0.
# То есть НЕ ИЗМЕРЕННАЯ цена выдавалась за измеренный ноль (инв. #17), и
# ошибка шла в сторону «чисто» — ровно класс `.claude/rules/deployment.md`.

def test_a_constant_tree_walk_is_the_subject_of_its_own_axis():
    """ПРЯМАЯ половина: постоянный обход ≥ порога — ПРЕДМЕТ, а не чистый род."""
    kind, why = ticc.walk_verdict_for(279, 279, 65, 32, 65, "ok")
    assert kind == "tree_walk"
    assert why == ""


def test_a_walk_growing_with_the_payload_is_not_the_subject():
    """ОБРАТНАЯ половина: обход, который объясняет доставка, находкой НЕ является."""
    kind, _why = ticc.walk_verdict_for(65, 32, 65, 32, 65, "ok")
    assert kind == "walk_scaled"


def test_a_small_constant_walk_is_a_named_kind_not_the_subject():
    """Третий род во второй НЕ схлопывается — у обхода так же, как у чтения."""
    kind, _why = ticc.walk_verdict_for(1, 1, 65, 32, 65, "ok")
    assert kind == "walk_small"


def test_walking_nothing_at_all_is_a_measurement_of_zero():
    kind, _why = ticc.walk_verdict_for(0, 0, 65, 32, 65, "ok")
    assert kind == "no_walk"


def test_a_walk_without_a_differential_is_unmeasured_not_the_subject():
    """Одна точка не различает «постоянный» и «по набору» — как и у чтения."""
    kind, why = ticc.walk_verdict_for(279, None, 65, None, 65, "ok")
    assert kind == "unmeasured"
    assert "дифференциал" in why


def test_zero_walks_need_no_differential():
    """ОБРАТНАЯ половина предыдущей: на нуле обходов второй прогон не нужен."""
    kind, why = ticc.walk_verdict_for(0, None, 65, None, 65, "ok")
    assert kind == "no_walk" and why == ""


def test_the_raised_state_outranks_the_walk_count():
    """Порядок осей тот же: «дверь упала» НИКОГДА не выдаётся за замер обхода."""
    kind, _why = ticc.walk_verdict_for(279, 279, 65, 32, 65, "raised")
    assert kind == "unmeasured"


def test_a_raised_door_with_no_walks_is_unmeasured_not_a_measured_zero():
    """РАЗЛИЧАЮЩАЯ сцена порядка осей: ИСТИННЫ ОБА условия сразу.

    Сцена выше оставляет мутацию «ноль обходов выше немоты» ЖИВОЙ: при 279
    обходах ветка нуля не срабатывает вовсе, и порядок осей ничего не решает.
    Различает их только `walks_full == 0` ПРИ `state == "raised"` — ровно та
    пара, на которой у соседней оси чтения сцена есть с самого начала. Правило,
    взятое у соседа, обязано быть ПЕРЕМЕРЕНО на своём предмете.
    """
    kind, _why = ticc.walk_verdict_for(0, 0, 65, 32, 65, "raised")
    assert kind == "unmeasured", "немота двери выдана за ЗАМЕР НУЛЯ обходов"


def test_the_walk_axis_uses_the_same_threshold_as_the_reading_axis():
    """Утверждение класса ОДНО, поэтому и граница одна — ВХОД, а не константа."""
    assert ticc.walk_verdict_for(40, 40, 65, 32, 65, "ok")[0] == "walk_small"
    assert ticc.walk_verdict_for(40, 40, 65, 32, 39, "ok")[0] == "tree_walk"


def test_a_door_that_walks_the_tree_and_reads_nothing_is_found(tmp_path):
    """ЖИВАЯ сцена предмета: обходит дерево, не открывает НИ ОДНОГО файла.

    Положительный контроль самой аварии: до ADR-1338 эта дверь выходила
    `no_file_read`, прибор отвечал кодом 0, и цена обхода НЕ ИЗМЕРЯЛАСЬ.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                  len(pages))
    row = _rows(got)["enforce_delivery_only_walks_the_whole_tree"]
    assert row["tree"] == 0, "сцена обязана не читать НИ ОДНОГО файла"
    assert row["walks"] >= 12
    assert row["kind"] == "no_file_read", "ось ЧТЕНИЯ не тронута ни байтом"
    assert row["walk_kind"] == "tree_walk"
    assert ticc.exit_code_for(got) == ticc.FOUND_EXIT


def test_a_door_whose_walk_scales_with_the_payload_stays_clean(tmp_path):
    """ОБРАТНАЯ половина живой сцены: тот же нуль чтений, а обход — по набору."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                  len(pages))
    row = _rows(got)["enforce_delivery_walks_once_per_page"]
    assert row["tree"] == 0
    assert row["walk_kind"] in {"walk_scaled", "walk_small"}, row["walk_kind"]
    assert row["walk_kind"] != "tree_walk"


def test_the_child_measurement_carries_the_walk_axis_too(tmp_path):
    """Вези одну ось — и у второй останется ОДНА точка, то есть НЕ ИЗМЕРЕНО.

    ⚠️ **Намеренная правка (ADR-1342, инв. #16: проверка УСИЛЕНА, а не
    ослаблена).** Прежде проба требовала РОВНО два ключа (`{"tree", "walks"}`)
    и этим запрещала дочернему замеру везти СОСТАВ дверей обхода. С ADR-1342
    дверей обхода НЕСКОЛЬКО, и «обходов 270» без имён не отличить от
    «обходов 270 модульным именем» — это РАЗНЫЕ утверждения. Поэтому ключей
    теперь ТРИ, и проба требует, чтобы состав ДОЕХАЛ непустым: равенство
    множеству стало СТРОЖЕ на один обязательный ключ, а не слабее.

    ⚠️ **Вторая намеренная правка (ADR-1357, инв. #16: проверка снова
    УСИЛЕНА).** Осей стало ЧЕТЫРЕ, и ключ `walk_names` обязан ехать из
    дочернего замера ВМЕСТЕ с прочими: не поедет — у оси имён останется ОДНА
    точка, а по одной точке «имена от набора НЕ зависят» и «растут вместе с
    ним» НЕРАЗЛИЧИМЫ, то есть род каждой двери стал бы `unmeasured` по вине
    самой меры. Равенство множеству стало строже ещё на один обязательный
    ключ; обоснование — в теле изменения и в журнале цикла.

    ⚠️ **Третья намеренная правка (ADR-1358, инв. #16: проверка УСИЛЕНА в
    третий раз).** Осей стало ПЯТЬ, и ключ `child_records` обязан ехать из
    дочернего замера по той же причине, что `walk_names`: не поедет — у оси
    ЗАПИСЕЙ останется одна точка, и род каждой двери станет `unmeasured` по
    вине самой меры. Равенство множеству строже ещё на один ОБЯЗАТЕЛЬНЫЙ ключ,
    а не слабее; что ключ доезжает НЕПУСТЫМ, утверждает отдельная проба
    `the_child_measurement_carries_the_records_axis_too` — здесь дверь сцены
    ребёнка не порождает вовсе, и требовать от неё записей значило бы
    покраснеть на ВЕРНОМ состоянии. Обоснование — в теле изменения, в ADR и в
    журнале цикла.

    ⚠️ **Четвёртая намеренная правка (ADR-1360, инв. #16: проверка УСИЛЕНА в
    четвёртый раз).** Осей стало ШЕСТЬ, и ключ `parses` обязан ехать из
    дочернего замера по той же причине, что `walk_names` и `child_records`:
    не поедет — у оси РАЗБОРА останется ОДНА точка, а по одной точке «разбор
    от набора НЕ зависит» и «растёт вместе с ним» НЕРАЗЛИЧИМЫ, то есть род
    каждой двери станет `unmeasured` по вине самой меры. Равенство множеству
    строже ещё на один ОБЯЗАТЕЛЬНЫЙ ключ, а не слабее; что ключ доезжает
    НЕПУСТЫМ, утверждает отдельная проба
    `the_child_measurement_carries_the_parse_axis_too` — здесь дверь сцены
    ничего не разбирает, и требовать от неё разборов значило бы покраснеть на
    ВЕРНОМ состоянии. Обоснование — в теле изменения, в ADR и в журнале цикла.

    ⚠️ **Пятая намеренная правка (ADR-1361, инв. #16: проверка УСИЛЕНА в пятый
    раз).** Осей стало СЕМЬ, и ключи `parse_chars`/`parse_bytes` обязаны ехать
    из дочернего замера по той же причине, что `parses`: не поедут — у оси
    РАЗМЕРА останется ОДНА точка, и род каждой двери станет `unmeasured` по
    вине самой меры. Ключей ДВА, а не один, потому что единицы РАЗНЫЕ:
    символы и байты сложить нельзя. Равенство множеству строже ещё на ДВА
    ОБЯЗАТЕЛЬНЫХ ключа, а не слабее; что они доезжают НЕПУСТЫМИ, утверждает
    отдельная проба `the_child_measurement_carries_the_volume_axis_too` —
    здесь дверь сцены не разбирает ничего, и требовать от неё объёма значило
    бы покраснеть на ВЕРНОМ состоянии. Обоснование — в теле изменения, в ADR и
    в журнале цикла.
    """
    root, pages = _fake_tree(tmp_path)
    counts, why = ticc._child_tree_counts(root, "fake_delivery.py",
                                          ticc.half_payload(pages))
    assert counts is not None, why
    seen = counts["enforce_delivery_only_walks_the_whole_tree"]
    assert set(seen) == {"tree", "walks", "walk_doors", "walk_names",
                         "spawn_enum", "child_records", "parses",
                         "parse_chars", "parse_bytes",
                         #: ВОСЬМАЯ ось (ADR-1362) едет ТЕМ ЖЕ дочерним
                         #: замером и ДВУМЯ ключами по единицам: доедь одна
                         #: сумма — она приехала бы без единицы вовсе.
                         "read_chars", "read_bytes",
                         #: ⚠️ ШЕСТАЯ намеренная правка (ADR-1363, инв. #16:
                         #: проверка УСИЛЕНА в шестой раз). Осей стало ДЕВЯТЬ,
                         #: и ключи `name_chars`/`name_bytes` обязаны ехать по
                         #: той же причине, что `parse_chars`: не поедут — у
                         #: оси РАЗМЕРА ИМЁН останется ОДНА точка, и род
                         #: каждой двери станет `unmeasured` по вине самой
                         #: меры. Ключей ДВА, потому что единицы РАЗНЫЕ:
                         #: `os.listdir(bytes)` отдаёт БАЙТЫ (замер 30.12).
                         #: Равенство множеству строже ещё на ДВА
                         #: ОБЯЗАТЕЛЬНЫХ ключа, а не слабее; что они доезжают
                         #: НЕПУСТЫМИ, утверждает отдельная проба
                         #: `the_child_measurement_carries_the_name_volume_axis_too`.
                         "name_chars", "name_bytes",
                         #: ⚠️ СЕДЬМАЯ намеренная правка (ADR-1364, инв. #16:
                         #: проверка УСИЛЕНА в седьмой раз). Осей стало
                         #: ДЕСЯТЬ, и ключи `record_chars`/`record_bytes`
                         #: обязаны ехать по той же причине, что `name_chars`:
                         #: не поедут — у оси РАЗМЕРА ПОТОКА останется ОДНА
                         #: точка, и род каждой двери станет `unmeasured` по
                         #: вине самой меры. Ключей ДВА, потому что единицы
                         #: РАЗНЫЕ: `communicate` в текстовом ладу отдаёт
                         #: `str` (ЗАМЕР 30.12). Равенство множеству строже
                         #: ещё на ДВА ОБЯЗАТЕЛЬНЫХ ключа, а не слабее; что
                         #: они доезжают НЕПУСТЫМИ, утверждает отдельная проба
                         #: `the_child_measurement_carries_the_record_volume_axis_too`.
                         #: ⚠️ **Намеренная правка ADR-1366 (инв. #16):**
                         #: ДВЕНАДЦАТАЯ ось добавила ОДИН ключ, и он ОДИН, а не
                         #: два, — у секунды ЦПУ второй единицы нет. Проверка
                         #: при этом СТРОЖЕ прежней: обязательных ключей стало
                         #: на один больше. Обоснование — в ADR-1366 и в
                         #: журнале цикла #1553.
                         #: ⚠️ **Намеренная правка ADR-1369 (инв. #16):**
                         #: ПЯТНАДЦАТАЯ ось добавила ключ `spawn_work_self` —
                         #: СОБСТВЕННУЮ работу двери во втором замере. Он и
                         #: есть ПОРОГ ДВЕНАДЦАТОЙ оси, и без него шум ПОРОГА
                         #: сложить с шумом постоянной части нечем: ось
                         #: объявляла бы НЕ ИЗМЕРЕНО у КАЖДОЙ двери по вине
                         #: самой меры. Проверка СТРОЖЕ прежней: обязательных
                         #: ключей стало на один больше. Обоснование — ADR-1369
                         #: и журнал цикла #1556.
                         "record_chars", "record_bytes", "spawn_work_cpu",
                         "spawn_work_self"}, seen
    assert seen["walks"] >= 12
    assert seen["walk_doors"] and sum(seen["walk_doors"].values()) == seen["walks"]
    #: Имена ДОЕХАЛИ непустыми: ключ, приехавший нулём у двери, которая
    #: перечисляет двенадцать каталогов, означал бы, что ось везут, а не
    #: меряют.
    assert seen["walk_names"] > 0, seen


def test_a_walk_subject_alone_yields_one_not_zero():
    """Код возврата спрашивает ОБЕ оси: иначе предмет обхода вернул бы 0."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "tree_walk"}]}
    assert ticc.exit_code_for(report) == ticc.FOUND_EXIT


def test_an_unmeasured_walk_alone_yields_two_not_zero():
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "unmeasured"}]}
    assert ticc.exit_code_for(report) == ticc.UNMEASURED_EXIT


def test_a_clean_pair_of_axes_still_yields_zero():
    """ОБРАТНАЯ половина обеих: чисто по ОБЕИМ осям — по-прежнему ноль."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "payload_only",
                        "walk_kind": "no_walk"}]}
    assert ticc.exit_code_for(report) == ticc.CLEAN_EXIT


def test_a_door_in_both_subjects_is_counted_once_in_the_fork():
    """Дверь — ОДНА, и сложить оси значило бы посчитать её ДВАЖДЫ (#1517)."""
    report = {"outcome": "measured", "repo_root": "/t",
              "delivery_module": "push_to_github.py",
              "rows": [{"door": "d", "kind": "tree_index",
                        "walk_kind": "tree_walk", "tree": 5000, "walks": 300}],
              "differential": {"taken": True, "pages_half": 32,
                               "kinds_half": 6, "kinds_full": 6}}
    text = ticc.render(report)
    assert "ВИЛКА населения предмета: 1 … 1" in text, text
    assert "по оси ЧТЕНИЯ 1, по оси ОБХОДА 1" in text


def test_the_report_names_the_walk_kind_of_every_door(tmp_path):
    """Род обхода ПЕЧАТАЕТСЯ: ось, о которой отчёт молчит, читателю не видна."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "threshold": len(pages)})
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                  len(pages))
    text = ticc.render(got)
    assert "итог по родам ОБХОДА" in text
    #: Ярлык спрашивается В СВОЕЙ ПОЗИЦИИ (в скобках у строки двери), а не
    #: «где-нибудь в тексте»: подстрочная проба была зелена от ярлыка СОСЕДНЕЙ
    #: оси и оставила мутацию «род обхода не печатается» ЖИВОЙ. Позиция и есть
    #: то, что видит читатель (урок #1407 о голове сообщения).
    assert f"[{ticc._WALK_LABEL['tree_walk']}]" in text, text
    assert ticc._WALK_LABEL["tree_walk"] not in ticc._LABEL["tree_index"], (
        "ярлык оси обхода — ПОДСТРОКА ярлыка оси чтения: любая проба на его "
        "присутствие станет тавтологией")


def test_the_walk_threshold_is_inclusive_at_the_boundary():
    """РОВНО порог есть ПРЕДМЕТ: «цена, которой набор не объясняет» включает край."""
    assert ticc.walk_verdict_for(65, 65, 65, 32, 65, "ok")[0] == "tree_walk"
    assert ticc.walk_verdict_for(64, 64, 65, 32, 65, "ok")[0] == "walk_small"


def test_the_child_mode_seals_the_walk_axis_as_unmeasured(tmp_path):
    """В дочернем режиме второй нагрузки НЕТ — ось обхода НЕ ИЗМЕРЕНА, не ноль."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "state": "ok", "tree": 0, "walks": 279,
                        "payload": 0}]}
    sealed = ticc.seal_rows_without_differential(report, 65, 65)
    row = sealed["rows"][0]
    assert row["walks_half"] is None
    assert row["walk_kind"] == "unmeasured"
    assert "дифференциал" in row["walk_why"]


# ══════════ ось ТРЕТЬЯ: ПЕРЕЧИСЛЕНИЕ ЧУЖИМ ПРОЦЕССОМ (ADR-1343) ═════════════
#
# Долг назван заказом G1294 п. 10 ТРЕТИЙ: «перечисление ЧУЖИМ ПРОЦЕССОМ
# (`git ls-tree`, `git ls-remote`, `git archive`) ни одной дверью интерпретатора
# не ловится, население НЕ ИЗМЕРЕНО». Дверь, за которую вершину обходит
# дочерний `git`, до этой оси выходила `no_walk` — родом, который таблица
# прибора зовёт штатным ЧИСТЫМ: цена НЕ ИЗМЕРЕНА, а вердикт — ЗАМЕР НУЛЯ
# (инв. #17), и ошибка шла в сторону «чисто».

def test_a_constant_child_enumeration_is_the_subject_of_its_own_axis():
    assert ticc.spawn_verdict_for(1, 1, 0, 65, 33, 1, "ok") == ("child_enum", "")


def test_a_child_enumeration_growing_with_the_payload_is_not_the_subject():
    """ОБРАТНАЯ половина: цена, которую набор ОБЪЯСНЯЕТ, предметом не является."""
    assert ticc.spawn_verdict_for(65, 33, 0, 65, 33, 1, "ok")[0] == "enum_scaled"


def test_no_child_spawn_at_all_is_a_measurement_of_zero():
    assert ticc.spawn_verdict_for(0, 0, 0, 65, 33, 1, "ok") == ("no_child_enum", "")


def test_a_point_question_to_a_child_is_not_an_enumeration():
    """`git rev-parse` × 66 — цена, но НЕ перечисление.

    Свести точечный зов с перечисляющим значило бы объявить предметом КАЖДУЮ
    дверь, спросившую вершину о её же существовании — дословная находка
    `cat-file -e` у соседа-прибора (ADR-1339).
    """
    assert ticc.spawn_observe(["git", "rev-parse", "HEAD"],
                              _subcommand_door())[0] == "point"
    assert ticc.spawn_verdict_for(0, 0, 0, 65, 33, 1, "ok")[0] == "no_child_enum"


def test_an_unparsed_spawn_is_unmeasured_not_a_measured_zero():
    kind, why = ticc.spawn_verdict_for(0, 0, 2, 65, 33, 1, "ok")
    assert kind == "unmeasured"
    assert "НЕ РАЗОБРАНО" in why


def test_a_missing_spawn_door_outranks_everything():
    kind, why = ticc.spawn_verdict_for(9, 9, 0, 65, 33, 1, "ok",
                                       ("subprocess.Popen.__init__ (нет)",))
    assert kind == "unmeasured"
    assert "НИЖНЕЙ ГРАНИЦЕЙ" in why


def test_a_foreign_spawn_door_in_the_module_is_unmeasured():
    kind, why = ticc.spawn_verdict_for(0, 0, 0, 65, 33, 1, "ok", (),
                                       ("os.system",))
    assert kind == "unmeasured"
    assert "os.system" in why and "МИМО" in why


def test_the_raised_state_outranks_the_spawn_count():
    assert ticc.spawn_verdict_for(0, 0, 0, 65, 33, 1, "raised")[0] == "unmeasured"


def test_a_child_enumeration_without_a_differential_is_unmeasured():
    kind, why = ticc.spawn_verdict_for(3, None, 0, 65, None, 1, "ok")
    assert kind == "unmeasured"
    assert "дифференциал" in why


def test_zero_child_enumerations_need_no_differential():
    """ЗАМЕР НУЛЯ честен и без второй нагрузки — иначе он стал бы «не измерено»."""
    assert ticc.spawn_verdict_for(0, None, 0, 65, None, 1, "ok")[0] == "no_child_enum"


def test_the_spawn_threshold_is_inclusive_at_the_boundary():
    assert ticc.spawn_verdict_for(2, 2, 0, 65, 33, 2, "ok")[0] == "child_enum"
    assert ticc.spawn_verdict_for(1, 1, 0, 65, 33, 2, "ok")[0] == "enum_scaled"


def test_the_spawn_axis_has_its_own_unit_and_not_the_payload_size():
    """Порог этой оси — НЕ размер набора, и это не вторая граница, а ЕДИНИЦА.

    Зов двери обхода перечисляет ОДИН каталог; зов `git ls-tree -r` — ВСЮ
    вершину. Возьми у третьей оси порог двух соседних (размер набора) — и
    единственный `ls-tree`, обходящий десятки тысяч путей, вышел бы
    «пропорциональным», то есть предмет исчез бы МОЛЧА.
    """
    assert ticc.spawn_verdict_for(1, 1, 0, 65, 33, 1, "ok")[0] == "child_enum"
    assert ticc.spawn_verdict_for(1, 1, 0, 65, 33, 65, "ok")[0] == "enum_scaled"


# ───────────────────── наблюдение об ОДНОМ порождении ────────────────────────

def _subcommand_door():
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    return mod._git_subcommand


def test_the_observation_names_three_kinds_apart():
    door = _subcommand_door()
    assert ticc.spawn_observe(["git", "-C", "/x", "ls-tree", "-r", "a"],
                              door) == ("enum", "git ls-tree")
    assert ticc.spawn_observe(["git", "cat-file", "-e", "a^{commit}"],
                              door) == ("point", "git cat-file")
    #: ⚠️ ИЗМЕНЕНО циклом #1529 (ADR-1345). Здесь стоя́л зов
    #: `["/usr/bin/python3.11", "-c", "x"]` с ожиданием `unparsed`, то есть
    #: утверждение «не `git` ⇒ мера не знает» — РОВНО то правило, которое
    #: ADR-1345 заменил: текст `x` лежит в argv, разбирается и перечисляющих
    #: зовов не несёт, значит род его ИЗМЕРЕН. Третий исход никуда не делся, и
    #: ниже он утверждается программой, о которой нет НИ ОДНОГО перечня.
    #: Утверждений тут стало БОЛЬШЕ, а не меньше (инв. #16).
    kind, label = ticc.spawn_observe(["/usr/bin/curl", "https://example"], door)
    assert kind == "unparsed" and "curl" in label
    kind, label = ticc.spawn_observe(["/usr/bin/python3.11", "-c", "x"], door)
    assert kind == "point" and "python3.11" in label
    kind, label = ticc.spawn_observe(
        ["/usr/bin/python3.11", "-c", "import os\nos.walk('.')\n"], door)
    assert kind == "enum" and "walk" in label


def test_an_undeclared_git_subcommand_is_unparsed_not_point():
    """Третий исход не схлопывается во второй: «не знаю» ≠ «не перечисляет»."""
    kind, label = ticc.spawn_observe(["git", "frobnicate"], _subcommand_door())
    assert kind == "unparsed"
    assert "frobnicate" in label


def test_an_empty_argv_is_unparsed():
    assert ticc.spawn_observe([], _subcommand_door())[0] == "unparsed"


def test_the_subcommand_parser_is_the_neighbours_own_door():
    """Своей копии разбора argv у прибора НЕТ, и это меряется `is`.

    Сверка ИМЁН мутанта со своей `def` ПЕРЕЖИЛА БЫ (урок #1385): «та же ли
    реализация» отвечает только тождество объекта.
    """
    import ast
    src = _SCRIPT.read_text(encoding="utf-8")
    own = {n.name for n in ast.walk(ast.parse(src))
           if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    assert "_git_subcommand" not in own, (
        "у прибора завелась СВОЯ копия разбора подкоманды — два правила на один "
        "вопрос, и мутация в одном не видна второму")
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    assert callable(mod._git_subcommand)


def test_a_neighbour_without_the_subcommand_door_is_unmeasured(tmp_path):
    """Наличие ВВЕЗЁННОЙ двери спрашивается ДО счёта, и «нет» — НЕ ИЗМЕРЕНО.

    Вопрос стои́т РОВНО в одном месте (`_neighbour`): второй отказ на то же
    утверждение дал бы ветку, НЕДОСТИЖИМУЮ ни для одной мутации.
    """
    (tmp_path / ticc.NEIGHBOUR_PROBER).write_text(
        "DEFAULT_PAYLOAD = ()\nDEFAULT_DELIVERY_MODULE = 'x.py'\n"
        "def collect_payload(root, globs, cap):\n    return []\n"
        "def declared_doors(src):\n    return []\n"
        "def door_argument(mod, src, door, payload):\n    return {}\n",
        encoding="utf-8")
    mod, why = ticc._neighbour(tmp_path)
    assert mod is None
    assert "_git_subcommand" in why and "НЕ ИЗМЕРЕНО" in why


def test_the_enumerating_and_point_lists_do_not_overlap():
    """Пересекись перечни — род зова зависел бы от порядка проверки."""
    assert not (ticc.ENUMERATING_GIT & ticc.POINT_GIT)
    assert "ls-tree" in ticc.ENUMERATING_GIT
    assert "ls-remote" in ticc.ENUMERATING_GIT
    assert "archive" in ticc.ENUMERATING_GIT
    assert "cat-file" in ticc.POINT_GIT


# ──────────────────────────── дверь счёта ПОРОЖДЕНИЯ ─────────────────────────

def test_the_spawn_door_counts_each_child_once_under_every_name():
    """ОДНО порождение — ОДИН счёт, сколькими бы именами его ни звали.

    Подмени `run` И `Popen` — и каждое порождение посчиталось бы ДВАЖДЫ, то
    есть все числа оси вышли бы вдвое (дословный урок #1517).
    """
    seen = []
    restore, named, missing = ticc.install_spawn_counter(seen.append)
    try:
        subprocess.run(["git", "--version"], capture_output=True)
        subprocess.check_output(["git", "--version"])
        proc = subprocess.Popen(["git", "--version"], stdout=subprocess.PIPE)
        proc.communicate()
    finally:
        restore()
    assert named == [ticc.SPAWN_DOOR[0]] and missing == []
    assert len(seen) == 3, seen


def test_os_popen_goes_through_the_counted_door_and_is_not_declared_foreign():
    """ЗАМЕР, а не рассуждение: объяви его чужим — покраснеешь на ВЕРНОМ коде.

    В CPython `os.popen` реализован ЧЕРЕЗ `Popen`, то есть ПОСЧИТАН. Порог
    «любая вторая дверь ⇒ НЕ ИЗМЕРЕНО» объявил бы неизмеренной дверь, которую
    мера видит — краснота на верном состоянии (урок ADR-1073).
    """
    seen = []
    restore, _named, _missing = ticc.install_spawn_counter(seen.append)
    try:
        os.popen("true").close()
    finally:
        restore()
    assert len(seen) == 1, seen
    assert "popen" not in ticc.FOREIGN_SPAWN_DOORS


def test_args_passed_by_keyword_are_observed_too():
    """Половина наблюдения — та же бомба, что половина инъекции."""
    seen = []
    restore, _named, _missing = ticc.install_spawn_counter(seen.append)
    try:
        subprocess.run(args=["git", "--version"], capture_output=True)
    finally:
        restore()
    assert seen and list(seen[0]) == ["git", "--version"], seen


def test_the_spawn_door_is_put_back_after_the_counter_is_restored():
    """Подмена, пережившая сцену, — дефект, даже когда она зелена (ADR-1075)."""
    before = subprocess.Popen.__init__
    restore, _named, _missing = ticc.install_spawn_counter(lambda _a: None)
    assert subprocess.Popen.__init__ is not before
    restore()
    assert subprocess.Popen.__init__ is before


def test_a_missing_spawn_door_is_a_third_outcome_not_a_zero():
    """«Умеет ли прибор посчитать» — ОТДЕЛЬНЫЙ вопрос, и ответ «нет» не ноль."""
    holders = dict(ticc._DOOR_HOLDERS)
    saved = ticc.SPAWN_DOOR

    class Bare:
        pass

    try:
        ticc._DOOR_HOLDERS["probe"] = Bare
        ticc.SPAWN_DOOR = ("probe.Nothing", "probe.Nothing", "__init__")
        restore, named, missing = ticc.install_spawn_counter(lambda _a: None)
        restore()
        assert named == [] and len(missing) == 1
        assert "носителя" in missing[0]
    finally:
        ticc.SPAWN_DOOR = saved
        ticc._DOOR_HOLDERS.clear()
        ticc._DOOR_HOLDERS.update(holders)


def test_a_foreign_spawn_door_is_found_by_ast():
    found = ticc.foreign_spawn_doors(
        "import os\nos.system('x')\nos.posix_spawn(1, 2, 3)\n")
    assert found == {"os.system", "os.posix_spawn"}


def test_the_counted_spawn_door_alone_is_clean():
    assert ticc.foreign_spawn_doors(
        "import subprocess\nsubprocess.run(['git'])\n") == set()


def test_the_prober_declares_no_foreign_spawn_door_of_its_own():
    """Положительный контроль НА СЕБЕ: мера, нарушающая своё правило, — украшение."""
    assert ticc.foreign_spawn_doors(_SCRIPT.read_text(encoding="utf-8")) == set()


# ──────────────────────── сцена: живая дверь и чужой процесс ─────────────────

def test_a_door_whose_child_enumerates_is_found(tmp_path):
    """ТОТ САМЫЙ дефект: ось обхода молчит ВЕРНО, а цена есть.

    Дверь не открывает ни файла и не зовёт ни одной двери интерпретатора —
    вершину за неё обходит дочерний `git`. До ADR-1343 род выходил `no_walk`.
    """
    root, pages = _fake_tree(tmp_path)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py"})
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                 len(pages), 1)
    row = _rows(got)["enforce_delivery_asks_a_child_to_enumerate"]
    assert row["spawn_enum"] == 1, row
    assert row["spawn_kind"] == "child_enum", row
    #: Обратная сторона находки: ОБЕ прежние оси у этой двери ЧИСТЫ, и именно
    #: поэтому до третьей оси цена была НЕ ИЗМЕРЕНА под видом ЗАМЕРА НУЛЯ.
    assert row["walks"] == 0 and row["walk_kind"] == "no_walk", row
    #: ⚠️ **Намеренная правка (ADR-1344, инв. #16: проверка УСИЛЕНА).** Долг,
    #: НАЗВАННЫЙ здесь циклом #1527, починен ЭТОЙ доставкой — своей работой, а
    #: не прицепом: `subprocess.run(..., capture_output=True)` зовёт `io.open`
    #: ДВАЖДЫ, оборачивая два дескриптора канала, и до ADR-1344 оба числились
    #: ЧТЕНИЕМ ВНЕ НАБОРА (у `enforce_delivery_toolchain` — ВСЕ 132 её чтения,
    #: замер 27.12). Прежняя редакция пробы требовала `tree == 2 × spawns`, то
    #: есть ЗАКРЕПЛЯЛА фантом; теперь утверждается И его отсутствие в предмете,
    #: И его присутствие СВОИМ числом — молча исчезнуть он по-прежнему не может,
    #: но и ценой двери больше не числится.
    assert row["tree"] == 0, row
    assert row["descriptors"] == 2 * row["spawns"], row
    #: А род оси ЧТЕНИЯ у неё — ЗАМЕР НУЛЯ, и это теперь ПРАВДА, а не фантом.
    assert row["kind"] in {"no_file_read", "payload_only"}, row


def test_a_door_whose_child_spawn_scales_with_the_payload_stays_clean(tmp_path):
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py"})
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                 len(pages), 1)
    row = _rows(got)["enforce_delivery_asks_a_child_per_page"]
    assert row["spawn_enum"] == len(pages), row
    assert row["spawn_kind"] == "enum_scaled", row


def test_a_door_asking_only_a_point_question_is_a_measured_zero(tmp_path):
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py"})
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                 len(pages), 1)
    row = _rows(got)["enforce_delivery_asks_a_child_one_point_question"]
    assert row["spawns"] == 1 and row["spawn_point"] == 1, row
    assert row["spawn_enum"] == 0 and row["spawn_kind"] == "no_child_enum", row


def test_a_door_asking_a_stranger_is_unmeasured_on_the_spawn_axis(tmp_path):
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py"})
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                 len(pages), 1)
    row = _rows(got)["enforce_delivery_asks_a_stranger"]
    assert row["spawn_unparsed"] == 1, row
    assert row["spawn_kind"] == "unmeasured", row
    assert "НЕ РАЗОБРАНО" in row["spawn_why"], row


def test_the_spawn_counter_is_put_back_after_the_measure(tmp_path):
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    before = subprocess.Popen.__init__
    ticc.measure(root, "fake_delivery.py", pages, mod)
    assert subprocess.Popen.__init__ is before


def test_the_child_measurement_carries_the_spawn_axis_too(tmp_path):
    """Везти одну ось значило бы оставить прочие с ОДНОЙ точкой."""
    root, pages = _fake_tree(tmp_path)
    counts, why = ticc._child_tree_counts(root, "fake_delivery.py",
                                          ticc.half_payload(pages))
    assert counts is not None, why
    seen = counts["enforce_delivery_asks_a_child_to_enumerate"]
    assert "spawn_enum" in seen, seen
    assert seen["spawn_enum"] == 1, seen


def test_the_report_names_the_spawn_kind_of_every_door(tmp_path):
    """Род порождения ПЕЧАТАЕТСЯ: ось, о которой отчёт молчит, читателю не видна."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "threshold": len(pages), "spawn_min": 1,
                "spawn_min_whence": "умолчание = 1 зов"})
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                 len(pages), 1)
    text = ticc.render(got)
    assert "итог по родам ПОРОЖДЕНИЯ" in text
    assert "дверь ПОРОЖДЕНИЯ посчитана: " + ticc.SPAWN_DOOR[0] in text
    #: Ярлык спрашивается В СВОЕЙ ПОЗИЦИИ (в скобках у строки двери), а не
    #: «где-нибудь в тексте» — урок #1407 о голове сообщения.
    assert f"[{ticc._SPAWN_LABEL['child_enum']}]" in text, text
    assert "порог ПЕРЕЧИСЛЕНИЯ ЧУЖИМ ПРОЦЕССОМ: 1" in text
    assert "git ls-tree" in text
    for other in (ticc._LABEL["tree_index"], ticc._WALK_LABEL["tree_walk"]):
        assert ticc._SPAWN_LABEL["child_enum"] not in other, (
            "ярлык третьей оси — ПОДСТРОКА ярлыка соседней: проба на его "
            "присутствие станет тавтологией")


def test_a_spawn_subject_alone_yields_one_not_zero():
    assert ticc.exit_code_for({"outcome": "measured", "rows": [
        {"kind": "no_file_read", "walk_kind": "no_walk",
         "spawn_kind": "child_enum"}]}) == 1


def test_an_unmeasured_spawn_alone_yields_two_not_zero():
    assert ticc.exit_code_for({"outcome": "measured", "rows": [
        {"kind": "no_file_read", "walk_kind": "no_walk",
         "spawn_kind": "unmeasured"}]}) == 2


def test_a_clean_triple_of_axes_still_yields_zero():
    assert ticc.exit_code_for({"outcome": "measured", "rows": [
        {"kind": "no_file_read", "walk_kind": "no_walk",
         "spawn_kind": "no_child_enum"}]}) == 0


def test_a_door_in_all_three_subjects_is_counted_once_in_the_fork(tmp_path):
    """Сложи оси — и ОДНА дверь посчиталась бы трижды (урок `run`/`Popen`)."""
    report = {"outcome": "measured", "repo_root": "/x",
              "delivery_module": "m.py", "payload_files": 2,
              "payload_globs": ["*"], "threshold": 2, "spawn_min": 1,
              "differential": {"taken": True, "pages_half": 1, "kinds_half": 1,
                               "kinds_full": 1},
              "rows": [{"door": "d", "state": "ok", "tree": 9, "payload": 0,
                        "walks": 9, "spawns": 1, "spawn_enum": 1,
                        "spawn_point": 0, "spawn_unparsed": 0,
                        "kind": "tree_index", "walk_kind": "tree_walk",
                        "spawn_kind": "child_enum"}]}
    text = ticc.render(report)
    assert "ВИЛКА населения предмета: 1 … 1" in text, text
    assert "по оси ПОРОЖДЕНИЯ 1" in text, text


def test_the_child_mode_seals_the_spawn_axis_as_unmeasured():
    """В дочернем режиме второй нагрузки НЕТ — ось НЕ ИЗМЕРЕНА, а не ноль."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "state": "ok", "tree": 0, "walks": 0,
                        "payload": 0, "spawns": 1, "spawn_enum": 1,
                        "spawn_point": 0, "spawn_unparsed": 0}]}
    sealed = ticc.seal_rows_without_differential(report, 65, 65, 1)
    row = sealed["rows"][0]
    assert row["spawn_enum_half"] is None
    assert row["spawn_kind"] == "unmeasured"
    assert "дифференциал" in row["spawn_why"]


def test_cli_spawn_threshold_is_an_input_that_changes_the_verdict(tmp_path):
    """Порог третьей оси — ВХОД, и ВЫБОР ПЕЧАТАЕТСЯ."""
    root, _pages = _fake_tree(tmp_path, pages=8, vocab=16)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--spawn-min", "9999", "--json"])
    data = json.loads(got.stdout)
    kinds = {r["door"]: r.get("spawn_kind") for r in data["rows"]}
    assert kinds["enforce_delivery_asks_a_child_to_enumerate"] == "enum_scaled"
    assert data["spawn_min"] == 9999 and data["spawn_min_whence"] == "ВХОД"
    plain = _cli(["--repo-root", str(root), "--delivery-module",
                  "fake_delivery.py", "--payload", "pages/*.md"])
    assert "порог ПЕРЕЧИСЛЕНИЯ ЧУЖИМ ПРОЦЕССОМ: 1 (умолчание = 1 зов)" \
        in plain.stdout


# ───────── обёртки канала: третий род НАБЛЮДЕНИЯ оси чтения (ADR-1344) ───────

def test_a_captured_spawn_leaves_wrappers_and_not_tree_reads(tmp_path):
    """ТОТ САМЫЙ фантом на НАСТОЯЩЕЙ мере, а не на подставленных числах.

    Дверь, порождающая `git` с захватом вывода, не открывает НИ ОДНОГО файла
    дерева — а до ADR-1344 ось чтения приписывала ей 2 чтения на порождение.
    """
    root, pages = _fake_tree(tmp_path)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    rows = _rows(got)
    spawner = rows["enforce_delivery_asks_a_child_to_enumerate"]
    assert spawner["spawns"] == 1, spawner
    assert spawner["descriptors"] == 2, spawner
    assert spawner["tree"] == 0, spawner
    #: Обёртка примером чтения дерева не становится: примеры — только пути.
    assert not spawner["examples"], spawner
    #: ТРЕТИЙ КАНАЛ той же оси: `input=` добавляет обёртку `stdin`, и ОДНО
    #: порождение даёт ТРИ. Потолок в две объявил бы эту дверь НЕ ИЗМЕРЕННОЙ.
    three = rows["enforce_delivery_asks_a_child_with_three_streams"]
    assert three["spawns"] == 1 and three["descriptors"] == 3, three
    assert three["tree"] == 0, three
    #: ОБРАТНАЯ половина: дверь, которая дерево ДЕЙСТВИТЕЛЬНО читает, считается
    #: как прежде, и обёрток у неё НОЛЬ — зачёт не трогает настоящий счёт.
    reader = rows["enforce_delivery_walks_the_tree"]
    assert reader["tree"] >= 16 and reader["descriptors"] == 0, reader


def test_a_bare_descriptor_without_a_spawn_is_unmeasured_on_the_real_measure(tmp_path):
    """Третий исход на настоящей мере: объяснить обёртку нечем.

    Ветка существует ровно затем, чтобы зачёт не стал дорогой МИМО предмета:
    дескриптор, открытый без единого порождения, мог висеть и над файлом
    дерева.
    """
    root, pages = _fake_tree(tmp_path)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py"})
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                  len(pages), 1)
    row = _rows(got)["enforce_delivery_opens_a_bare_descriptor"]
    assert row["descriptors"] == 1 and row["spawns"] == 0, row
    assert row["kind"] == "unmeasured", row
    assert "ДЕСКРИПТОРА" in row["why"], row
    #: ОБРАТНАЯ половина: у соседней двери тот же счёт обёрток ОБЪЯСНЁН
    #: порождением, и ось отвечает, а не молчит.
    ok_row = _rows(got)["enforce_delivery_asks_a_child_to_enumerate"]
    assert ok_row["kind"] != "unmeasured", ok_row


def test_the_sealed_row_asks_the_attribution_too(tmp_path):
    """Дочерний замер судит обёртки СВОИМ зачётом, а не берёт род у родителя."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "state": "ok", "tree": 0, "walks": 0,
                        "payload": 0, "descriptors": 4, "spawns": 1,
                        "spawn_enum": 0, "spawn_point": 0,
                        "spawn_unparsed": 0}]}
    sealed = ticc.seal_rows_without_differential(report, 65, 65, 1)
    row = sealed["rows"][0]
    assert row["kind"] == "unmeasured", row
    assert "ДЕСКРИПТОРА" in row["why"], row
    #: ОБРАТНАЯ половина: обёртки в пределах потолка — род прежний.
    report2 = {"outcome": "measured",
               "rows": [{"door": "d", "state": "ok", "tree": 0, "walks": 0,
                         "payload": 0, "descriptors": 2, "spawns": 1,
                         "spawn_enum": 0, "spawn_point": 0,
                         "spawn_unparsed": 0}]}
    row2 = ticc.seal_rows_without_differential(report2, 65, 65, 1)["rows"][0]
    assert row2["kind"] == "no_file_read", row2


def test_the_report_prints_the_wrappers_apart_from_the_tree_reads(tmp_path):
    """Число обёрток ПЕЧАТАЕТСЯ всегда и своим словом — вместе с потолком.

    «Измерено и равно нулю» обязано быть отличимо от «не спрашивали» (инв. #17),
    поэтому строка двери несёт обёртки и при нуле.
    """
    root, pages = _fake_tree(tmp_path)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "payload_globs": ["pages/*.md"], "payload_whence": "ВХОД",
                "payload_files": len(pages), "threshold": len(pages),
                "threshold_whence": "ВХОД", "spawn_min": 1,
                "spawn_min_whence": "умолчание = 1 зов"})
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                  len(pages), 1)
    text = ticc.render(got)
    assert "обёрток канала 2 при потолке 3" in text, text
    #: ОБРАТНАЯ половина: у двери, не порождающей процессов, напечатан НОЛЬ, а
    #: не пропуск — иначе «не спрашивали» и «ноль» слились бы.
    assert "обёрток канала 0 при потолке 0" in text, text
    assert "обёртки канала В ПРЕДМЕТ ЧТЕНИЯ НЕ ВХОДЯТ (ADR-1344)" in text, text


# --------------------------------------------------------------------------
# ADR-1346 · ПУТЬ-ПЕРЕДАННАЯ ПРОГРАММА СУДИТСЯ ПО ТЕКСТУ НАЗВАННОГО ФАЙЛА
# --------------------------------------------------------------------------
#: Родов ПЕРЕДАЧИ питоновой программы два, и до ADR-1346 судился ОДИН: `-c`
#: несёт ТЕКСТ, путь несёт ИМЯ. Прежняя редакция печатала у обоих причину
#: «переданной программы в argv нет, судить нечего», и для пути она была
#: ЛОЖНА — файл лежит в том же дереве. Замер 28.12 назвал население: СЕМЬ
#: зовов, шесть из них в живом `push_to_github.py`.
_ENUMERATING_PROGRAM = "import pathlib\nlist(pathlib.Path('.').rglob('*.md'))\n"
_POINT_PROGRAM = "import sys\nprint(sys.version)\n"


def test_a_path_handed_program_is_judged_by_the_named_files_text(tmp_path):
    """Путь к файлу ⇒ род берётся у ТЕКСТА файла, а не «судить нечего»."""
    script = tmp_path / "walker.py"
    script.write_text(_ENUMERATING_PROGRAM, encoding="utf-8")
    kind, label = ticc.foreign_spawn_observe([sys.executable, str(script)])
    assert kind == "enum", (kind, label)
    assert "rglob" in label and "walker.py" in label, label


def test_a_path_handed_program_without_enumeration_is_a_measured_zero(tmp_path):
    """ОБРАТНАЯ половина: разобран и зовов НЕТ ⇒ `point`, а не `unparsed`.

    Без неё мера могла бы звать `enum` всё подряд и выглядеть рабочей.
    """
    script = tmp_path / "quiet.py"
    script.write_text(_POINT_PROGRAM, encoding="utf-8")
    kind, label = ticc.foreign_spawn_observe([sys.executable, str(script)])
    assert kind == "point", (kind, label)
    assert "перечисляющих зовов в ней НЕТ" in label, label


def test_a_path_that_does_not_resolve_stays_unmeasured_with_a_reason(tmp_path):
    """Файла нет ⇒ ТРЕТИЙ исход с НАЗВАННОЙ причиной (инв. #17)."""
    kind, label = ticc.foreign_spawn_observe(
        [sys.executable, str(tmp_path / "нет-такого.py")])
    assert kind == "unparsed", (kind, label)
    assert "не открыт" in label and "нет-такого.py" in label, label


def test_undecodable_program_bytes_are_unmeasured_not_a_zero(tmp_path):
    """Байты не декодируются ⇒ `unparsed` с причиной, а НЕ `point`."""
    script = tmp_path / "binary.py"
    script.write_bytes(b"\xff\xfe\x00 not utf-8 \xff")
    kind, label = ticc.foreign_spawn_observe([sys.executable, str(script)])
    assert kind == "unparsed", (kind, label)
    assert "не декодируются" in label, label


def test_a_broken_program_file_is_unmeasured_not_a_measured_zero(tmp_path):
    """Файл есть, синтаксис бит ⇒ `unparsed`, а не «зовов нет»."""
    script = tmp_path / "broken.py"
    script.write_text("def (:\n", encoding="utf-8")
    kind, label = ticc.foreign_spawn_observe([sys.executable, str(script)])
    assert kind == "unparsed", (kind, label)
    assert "не разбирается" in label, label


def test_a_bare_interpreter_flag_does_not_hide_the_program_path(tmp_path):
    """`python3 -u walker.py` — тот же предмет: объявленный ключ пропускается."""
    script = tmp_path / "walker.py"
    script.write_text(_ENUMERATING_PROGRAM, encoding="utf-8")
    kind, label = ticc.foreign_spawn_observe([sys.executable, "-u", str(script)])
    assert kind == "enum", (kind, label)


def test_an_undeclared_flag_is_unmeasured_because_it_may_carry_an_operand():
    """НЕОБЪЯВЛЕННЫЙ ключ ⇒ fail-CLOSED, а не «пропустим и возьмём следующее».

    У `-W` есть ОПЕРАНД: приняв его за путь программы, мера судила бы файл,
    которого интерпретатор не запускал.
    """
    kind, label = ticc.foreign_spawn_observe(
        [sys.executable, "-W", "ignore", "whatever.py"])
    assert kind == "unparsed", (kind, label)
    assert "`-W`" in label and "ОПЕРАНД" in label, label


def test_a_module_handed_program_names_its_own_reason():
    """`-m` — ДРУГОЙ род передачи, и причина обязана это назвать.

    Текста модуля в argv нет, и сваливать его в одну причину с путём значило
    бы вернуть ровно ту ложную причину, которую ADR-1346 снял.
    """
    kind, label = ticc.foreign_spawn_observe([sys.executable, "-m", "pytest"])
    assert kind == "unparsed", (kind, label)
    assert "`-m`" in label and "другой род передачи" in label, label


def test_the_minus_c_text_still_outranks_a_path_on_the_same_argv(tmp_path):
    """`-c` читается ПЕРВЫМ: исполняется именно он, а не файл рядом в argv."""
    script = tmp_path / "walker.py"
    script.write_text(_ENUMERATING_PROGRAM, encoding="utf-8")
    kind, label = ticc.foreign_spawn_observe(
        [sys.executable, "-c", _POINT_PROGRAM, str(script)])
    assert kind == "point", (kind, label)
    assert "-c" in label, label


def test_the_name_still_gates_how_the_path_operand_is_read(tmp_path):
    """НЕ интерпретатор ⇒ путь программой не читается (`sh walker.py`).

    Иначе любая программа с питоновым файлом в argv получала бы питонов род.
    """
    script = tmp_path / "walker.py"
    script.write_text(_ENUMERATING_PROGRAM, encoding="utf-8")
    kind, label = ticc.foreign_spawn_observe(["/bin/sh", str(script)])
    assert kind == "unparsed", (kind, label)
    assert "не объявлена ни одним перечнем" in label, label


def test_the_door_does_not_pay_on_the_axis_it_measures(tmp_path):
    """Чтение файла программы идёт МИМО счётной двери.

    Положительный контроль несущей половины: читай дверь счётным `io.open` —
    каждый спрошенный ребёнок прибавлял бы прибору по чтению ВНЕ набора, то
    есть мера ДВИГАЛА БЫ СОБСТВЕННОЕ ЧИСЛО в сторону находки.
    """
    script = tmp_path / "walker.py"
    script.write_text(_ENUMERATING_PROGRAM, encoding="utf-8")
    seen = []
    real_open = io.open

    def counting(file, *a, **k):
        seen.append(str(file))
        return real_open(file, *a, **k)

    io.open, builtins.open = counting, counting
    try:
        kind, _ = ticc.foreign_spawn_observe([sys.executable, str(script)])
    finally:
        io.open, builtins.open = real_open, real_open
    assert kind == "enum", kind
    #: ОБРАТНАЯ половина: подмена РАБОТАЕТ — иначе пустой список значил бы
    #: «счётчик не стоял», а не «дверь мимо него прошла».
    probe = tmp_path / "probe.txt"
    probe.write_text("x", encoding="utf-8")
    io.open, builtins.open = counting, counting
    try:
        probe.read_text(encoding="utf-8")
    finally:
        io.open, builtins.open = real_open, real_open
    assert any("probe.txt" in s for s in seen), seen
    assert not any("walker.py" in s for s in seen), seen


def test_the_door_does_not_pay_on_the_parse_axis_it_measures(tmp_path):
    """СОБСТВЕННЫЙ разбор прибора не ложится на ось РАЗБОРА судимой двери.

    Положительный контроль ADR-1367 и дословный двойник соседа
    `the_door_does_not_pay_on_the_axis_it_measures`, который ту же мысль
    закрывает на оси ЧТЕНИЯ. До починки `parse_chars` выходил РОВНО длиной
    переданной программы: замер 30.12 дал **34** символа у
    `sum(i * i for i in range(3000000))` и **29** у `import time;
    time.sleep(0.35)` — совпадение до символа, то есть мера ДВИГАЛА
    СОБСТВЕННОЕ ЧИСЛО у двери, которую в этот миг судит.

    Оба рода ПЕРЕДАЧИ спрашиваются отдельно (ADR-1346): `-c` несёт ТЕКСТ,
    путь несёт ИМЯ, и разбор у них идёт одной дверью вердикта — значит
    мимо счётчика обязаны пройти ОБА.
    """
    script = tmp_path / "walker.py"
    script.write_text(_ENUMERATING_PROGRAM, encoding="utf-8")
    handed = "sum(i * i for i in range(3000000))"
    seen = []

    def bump(mode, only_ast, source):
        seen.append(ticc.parse_source_size(source))

    restore, named, missing = ticc.install_parse_counter(bump)
    #: Предпосылка сцены: дверь счёта СТОИТ. Не стои́т ⇒ пустой список
    #: значил бы «счётчика не было», а не «дверь мимо него прошла», и
    #: проба молчала бы ровно от того дефекта, против которого написана.
    try:
        assert named and not missing, (named, missing)
        by_text, _ = ticc.foreign_spawn_observe([sys.executable, "-c", handed])
        by_path, _ = ticc.foreign_spawn_observe([sys.executable, str(script)])
    finally:
        restore()
    assert by_text == "point", by_text
    assert by_path == "enum", by_path
    #: НИ ОДНОГО зова посчитанной двери: ни длиной текста, ни длиной файла.
    assert seen == [], seen

    #: ОБРАТНАЯ половина: подмена РАБОТАЕТ. Без неё утверждение выше
    #: держалось бы на том, что счётчик вообще ничего не ловит.
    caught = []
    restore, named, missing = ticc.install_parse_counter(
        lambda mode, only_ast, source: caught.append(
            ticc.parse_source_size(source)))
    try:
        ast.parse(handed)
    finally:
        restore()
    assert caught == [(len(handed), "chars")], caught


def test_one_verdict_door_serves_both_ways_of_handing_a_program(tmp_path):
    """Правило вердикта ОДНО на оба рода передачи, и это меряется AST.

    Разойдись копии — один и тот же текст судился бы по-разному в
    зависимости от того, КАК он доехал (урок ADR-1073).
    """
    src = (_ROOT / "scripts" / "tree_index_cost_census.py").read_text(
        encoding="utf-8")
    tree = ast.parse(src)
    observe = next(n for n in ast.walk(tree)
                   if isinstance(n, ast.FunctionDef)
                   and n.name == "foreign_spawn_observe")
    called = {n.func.id for n in ast.walk(observe)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "_verdict_on_program_text" in called, sorted(called)
    #: Своей копии разбора у проводки нет НИ ОДНОЙ: `enumerating_calls_in`
    #: зовётся ТОЛЬКО из общей двери вердикта.
    assert "enumerating_calls_in" not in called, sorted(called)


def test_the_surface_is_an_input_and_the_choice_is_printed(tmp_path):
    """Охват — ВХОД (урок ADR-1219), и ВЫБОР ПЕЧАТАЕТСЯ."""
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    src = ("def enforce_delivery_one(files: list):\n    return True\n"
           "def owner_gate_verdict(files: list):\n    return True\n")
    assert mod.declared_doors(src) == ["enforce_delivery_one"]
    assert mod.declared_doors(src, ("enforce_delivery", "owner_gate")) == \
        ["enforce_delivery_one", "owner_gate_verdict"]
    #: Умолчание не изменилось ни для одного существующего зова.
    assert mod.declared_doors(src, None) == ["enforce_delivery_one"]


def test_a_named_surface_a_neighbour_cannot_take_is_unmeasured(tmp_path):
    """Сосед не умеет охвата ⇒ НЕ ИЗМЕРЕНО, а не молчаливый возврат.

    Возврат к умолчанию ответил бы о поверхности, которой никто не
    спрашивал, — дословный урок `pyflakes`.
    """
    root, pages = _fake_tree(tmp_path)

    class _Old:
        DOOR_PREFIX = "enforce_delivery"
        DEFAULT_PAYLOAD = ("pages/*.md",)
        DEFAULT_DELIVERY_MODULE = "fake_delivery.py"

        @staticmethod
        def declared_doors(src):            # БЕЗ входа охвата, как было до 1346
            return ["enforce_delivery_one"]

        collect_payload = staticmethod(lambda *a, **k: [])
        door_argument = staticmethod(lambda *a, **k: {"state": "built",
                                                     "arg": []})
        _git_subcommand = staticmethod(lambda items: "")

    got = ticc.measure(root, "fake_delivery.py", pages, _Old,
                       ("owner_gate",))
    assert got["outcome"] == "unmeasured", got
    assert "сосед-прибор его не принимает" in got["why"], got["why"]
    assert "owner_gate" in got["why"], got["why"]


def test_the_differential_child_is_handed_the_same_surface():
    """Охват едет РЕБЁНКУ: половина инъекции — та же бомба.

    Не поехал бы — родитель мерил бы НАЗВАННУЮ поверхность, ребёнок
    поверхность УМОЛЧАНИЯ, и род каждой лишней двери стал бы «НЕ ИЗМЕРЕНО»
    по вине самой меры.
    """
    src = (_ROOT / "scripts" / "tree_index_cost_census.py").read_text(
        encoding="utf-8")
    tree = ast.parse(src)
    child = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                 and n.name == "_child_tree_counts")
    assert "prefixes" in [a.arg for a in child.args.args], ast.dump(child.args)
    assert "--door-prefix" in ast.unparse(child), "охват не уехал в argv ребёнка"
    #: И проводка: дифференциал ПЕРЕДАЁТ охват, а не берёт умолчание.
    diff = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                and n.name == "apply_differential")
    call = next(n for n in ast.walk(diff) if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Name)
                and n.func.id == "_child_tree_counts")
    assert "prefixes" in ast.unparse(call), ast.unparse(call)


# --------------------------------------------------------------------------
# КОНТЕКСТ двери — ВХОД, а не среда зовущего (ADR-1349, одиннадцатый долг G1300)
# --------------------------------------------------------------------------
#
# Авария, которую воспроизводят эти сцены, ИЗМЕРЕНА (#1533, живой
# `owner_gate_verdict`, те же байты, та же нагрузка): с `SPA_AUTONOMOUS=1` в
# окружении дверь давала **1** порождение, без неё — **0**, и ОБА раза строка
# выходила `clean` без единой названной причины. Прибор отвечал о СРЕДЕ
# ЗОВУЩЕГО, а печатал это как свойство ДВЕРИ — хуже «не измерено»: число
# ВЫГЛЯДИТ измеренным в обе стороны.

_CTX_DOOR = ("def owner_gate_verdict(files: list, message: str, runner=None,\n"
             "                      autonomous=None, verified=None):\n"
             "    import os\n"
             "    if autonomous is None:\n"
             "        autonomous = os.environ.get('SPA_AUTONOMOUS') == '1'\n"
             "    if verified is None:\n"
             "        verified = os.environ.get('SPA_SITE_PUSH_VERIFIED') == '1'\n"
             "    return bool(autonomous and not verified)\n")

_CTX_FREE_DOOR = ("def enforce_delivery_one(files: list):\n"
                  "    return True\n")


def _ctx_neighbour():
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    return mod


def test_a_door_that_never_names_the_context_is_a_measured_zero():
    """Дверь контекста НЕ НАЗЫВАЕТ ⇒ `context_free`, и это ЗАМЕР.

    Обратная половина несущая: таких дверей ДЕВЯТНАДЦАТЬ из двадцати (замер
    #1533), и объяви мера их «не измеренными» — правка покрасила бы ВЕРНОЕ
    состояние у всего охвата, то есть вышла бы ослаблением под видом починки
    (урок ADR-1073).
    """
    mod = _ctx_neighbour()
    got = mod.context_arguments(_CTX_FREE_DOOR, "enforce_delivery_one", None)
    assert got["state"] == "context_free", got
    assert got["kwargs"] == {}, got
    #: И НАЗВАННЫЙ контекст её тоже не трогает — ей его нечем принять, но и
    #: спрашивать не о чем: путь двери от среды не зависит.
    named = mod.context_arguments(_CTX_FREE_DOOR, "enforce_delivery_one",
                                  {"autonomous": True})
    assert named["state"] == "context_free", named
    assert named["kwargs"] == {}, named


def test_an_unnamed_context_on_a_dependent_door_is_unmeasured_not_a_zero():
    """Вход НЕ НАЗВАН у зависящей двери ⇒ НЕ ИЗМЕРЕНО с ПРИЧИНОЙ.

    Это предмет ADR-1349 дословно: подставить `False` значило бы записать
    сегодняшнее молчание явно, а позвать дверь без контекста — ответить о
    среде ЗОВУЩЕГО и напечатать это как свойство двери.
    """
    mod = _ctx_neighbour()
    got = mod.context_arguments(_CTX_DOOR, "owner_gate_verdict", None)
    assert got["state"] == "unmeasured", got
    assert "НЕ ИЗМЕРЕНО" in got["reason"], got["reason"]
    assert "среды ЗОВУЩЕГО" in got["reason"], got["reason"]
    #: Причина НАЗЫВАЕТ переменные поимённо — иначе читатель не узнает, какой
    #: вход закрыл бы немоту.
    assert "SPA_AUTONOMOUS" in got["reason"], got["reason"]
    assert "SPA_SITE_PUSH_VERIFIED" in got["reason"], got["reason"]
    #: Подстановки НЕТ ни в каком виде: ключа аргументов в этом исходе нет.
    assert "kwargs" not in got, got


def test_a_named_context_rides_as_arguments_and_the_choice_is_printed():
    """Вход НАЗВАН ⇒ значения едут АРГУМЕНТАМИ, и выбор ПЕЧАТАЕТСЯ."""
    mod = _ctx_neighbour()
    got = mod.context_arguments(_CTX_DOOR, "owner_gate_verdict",
                                {"autonomous": True, "verified": False})
    assert got["state"] == "named", got
    assert got["kwargs"] == {"autonomous": True, "verified": False}, got
    assert "ВХОД" in got["whence"], got["whence"]
    assert "autonomous=True" in got["whence"], got["whence"]


def test_the_named_context_does_not_touch_the_process_environment():
    """Контекст едет аргументом, а окружение прибора НЕ ТРОГАЕТСЯ.

    Правка `os.environ` сдвинула бы ВЕСЬ замер, включая соседние двери, —
    то есть мера платила бы на оси, которую мерит (ADR-1346 п. 4).
    """
    mod = _ctx_neighbour()
    before = dict(os.environ)
    mod.context_arguments(_CTX_DOOR, "owner_gate_verdict",
                          {"autonomous": True, "verified": True})
    assert dict(os.environ) == before, "прибор тронул окружение процесса"
    #: И в коде прибора нет ни одной записи в окружение — меряется AST, а не
    #: совпадением строки: `os.environ` читается законно.
    src = (_ROOT / "scripts" / "origin_tip_read_census.py").read_text(
        encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef)
              and n.name in {"context_arguments", "declared_context_params"})
    for node in ast.walk(fn):
        if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
            assert "environ" not in ast.unparse(node), ast.unparse(node)


def test_a_context_the_door_does_not_declare_is_unmeasured():
    """Вход НАЗВАН, а параметра у двери НЕТ ⇒ НЕ ИЗМЕРЕНО со СВОЕЙ причиной.

    Второй `unmeasured` во второй, НЕ склеиваемый с первым: первый — о
    НЕНАЗВАННОМ входе прибора, этот — о двери, которой контекст можно задать
    только через окружение. Склей их — и читатель не узнает, что именно
    чинить (дефект ADR-897 п. 2, дословно урок ADR-1348).
    """
    mod = _ctx_neighbour()
    src = _CTX_DOOR.replace(
        "                      autonomous=None, verified=None):", "):"
    ).replace("    if autonomous is None:\n", "    autonomous = None\n    if True:\n"
    ).replace("    if verified is None:\n", "    verified = None\n    if True:\n")
    got = mod.context_arguments(src, "owner_gate_verdict",
                                {"autonomous": True})
    assert got["state"] == "unmeasured", got
    assert "НЕ ОБЪЯВЛЯЕТ" in got["reason"], got["reason"]
    assert "сдвинула бы ВЕСЬ замер" in got["reason"], got["reason"]
    #: И причины ДВУХ немот РАЗНЫЕ — иначе одна покрывала бы два состояния.
    other = mod.context_arguments(_CTX_DOOR, "owner_gate_verdict", None)
    assert other["reason"] != got["reason"], got["reason"]


def test_the_context_question_is_asked_by_declaration_not_by_a_raised_error():
    """«Принимает ли дверь контекст» спрашивается ПО ОБЪЯВЛЕНИЮ.

    Ловлей `TypeError` у настоящего зова спрашивать нельзя: дверь внутри
    зовёт сторожа подпроцессом, и `TypeError` ОТТУДА доложился бы как
    «дверь контекста не принимает» — своя ошибка зова под видом находки
    (дефект ADR-897 п. 2, находка #1532 п. 4).
    """
    src = (_ROOT / "scripts" / "origin_tip_read_census.py").read_text(
        encoding="utf-8")
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
              and n.name == "declared_context_params")
    body = ast.unparse(fn)
    assert "ast.parse" in body, body
    #: ⚠️ Спрашивать надо ОБЕ функции, и это ЗАМЕР: мутация M21 первого
    #: прогона #1533 обернула зов `declared_context_params` в `try/except`
    #: ВНУТРИ `context_arguments` — то есть в СОСЕДНЕЙ функции — и ВЫЖИЛА,
    #: потому что проба смотрела только в саму дверь разбора. «Вопрос задан
    #: по объявлению» есть свойство ПУТИ, а не одного кадра.
    caller = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                  and n.name == "context_arguments")
    for owner in (fn, caller):
        for node in ast.walk(owner):
            assert not isinstance(node, ast.Try), (
                f"в `{owner.name}` вопрос задан ловлей исключения: "
                + ast.unparse(node)[:160])


def test_the_measure_refuses_the_row_instead_of_calling_without_context():
    """Немота контекста ОСТАНАВЛИВАЕТ зов двери, а не красит его нулём.

    Положительный контроль на ПРОВОДКЕ: позови мера дверь всё равно —
    строка вышла бы `ok` с числом, добытым из среды прибора.
    """
    src = (_ROOT / "scripts" / "tree_index_cost_census.py").read_text(
        encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef) and n.name == "measure")
    body = ast.unparse(fn)
    assert "context_arguments" in body, body
    assert "ctx['kwargs']" in body or "**ctx[\"kwargs\"]" in body, body
    #: Ветка отказа стои́т ДО зова и даёт НЕ `ok`.
    assert "ctx['state'] == 'unmeasured'" in body, body


def test_the_differential_child_is_handed_the_same_context():
    """Контекст едет РЕБЁНКУ: половина инъекции — та же бомба.

    Не поехал бы — родитель мерил бы дверь ПОД НАЗВАННЫМ контекстом, а
    ребёнок объявил бы её НЕ ИЗМЕРЕННОЙ, и половины дифференциала сошлись бы
    по РАЗНЫМ утверждениям.
    """
    src = (_ROOT / "scripts" / "tree_index_cost_census.py").read_text(
        encoding="utf-8")
    tree = ast.parse(src)
    child = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                 and n.name == "_child_tree_counts")
    assert "context" in [a.arg for a in child.args.args], ast.dump(child.args)
    #: ⚠️ Подстрока `--door-` на этот вопрос НЕ ОТВЕЧАЕТ, и это ЗАМЕР, а не
    #: предосторожность: мутация M15 первого прогона #1533 сняла проброс
    #: контекста и ВЫЖИЛА — в argv ребёнка `--door-` встречается ТРИЖДЫ
    #: (охват, сообщение, контекст), и снятие одного из трёх подстроку не
    #: двигает. Спрашивать надо ПРОВОДКУ: есть ли в argv элемент, ПРОИЗВОДНЫЙ
    #: от имени `context` (дословно урок «проба на ОДИН символ не различает
    #: ничего»).
    run_call = next(n for n in ast.walk(child) if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Attribute)
                    and n.func.attr == "run")
    argv = run_call.args[0]
    assert isinstance(argv, ast.List), ast.unparse(argv)
    carried = [el for el in argv.elts
               if any(isinstance(x, ast.Name) and x.id == "context"
                      for x in ast.walk(el))]
    assert carried, ("в argv ребёнка нет ни одного элемента, производного от "
                     "`context` — контекст не уехал: " + ast.unparse(argv))
    #: И он несёт ИМЕНА входов, а не только значения.
    assert any("--door-" in ast.unparse(el) for el in carried), \
        ast.unparse(argv)
    diff = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                and n.name == "apply_differential")
    call = next(n for n in ast.walk(diff) if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Name)
                and n.func.id == "_child_tree_counts")
    assert "context" in ast.unparse(call), ast.unparse(call)


def test_the_context_parameter_list_lives_in_exactly_one_place():
    """Перечень параметров контекста ОБЪЯВЛЕН ОДИН раз, у соседа.

    Два объявления одного перечня суть ДВА правила (урок ADR-1330): разойдись
    они — прибор принимал бы вход, которого дверь не знает, либо молчал бы о
    том, который знает.
    """
    census = (_ROOT / "scripts" / "tree_index_cost_census.py").read_text(
        encoding="utf-8")
    assert "CONTEXT_ENV_BY_PARAM = " not in census, \
        "у прибора завелась СВОЯ копия перечня параметров контекста"
    mod = _ctx_neighbour()
    assert set(mod.CONTEXT_ENV_BY_PARAM) == {"autonomous", "verified"}, \
        mod.CONTEXT_ENV_BY_PARAM


def test_a_neighbour_without_the_context_door_is_refused(tmp_path):
    """Сосед БЕЗ двери контекста ⇒ `_neighbour` ОТКАЗЫВАЕТ с причиной.

    ⚠️ Сцена появилась ПОСЛЕ прогона: мутация M22 первого прогона #1533 сняла
    `context_arguments` из перечня обязательных дверей соседа и **ВЫЖИЛА** —
    все прежние сцены передают подменного соседа ПРЯМО в `measure`, минуя
    `_neighbour`, то есть проверку перечня не проходит НИ ОДНА. Дыра СЦЕН
    (урок #1202/#1217), а не дефект кода.

    Обратная половина: НАСТОЯЩИЙ сосед дерева эту дверь несёт, иначе сцена
    краснела бы на верном состоянии.
    """
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    live = (_ROOT / "scripts" / ticc.NEIGHBOUR_PROBER).read_text(
        encoding="utf-8")
    assert "def context_arguments(" in live, "живой сосед двери не несёт"
    crippled = live.replace("def context_arguments(",
                            "def _context_arguments_renamed(", 1)
    assert crippled != live
    (scripts / ticc.NEIGHBOUR_PROBER).write_text(crippled, encoding="utf-8")

    mod, why = ticc._neighbour(scripts)
    assert mod is None, "соседа без двери контекста прибор ПРИНЯЛ"
    assert "context_arguments" in why, why
    assert "НЕ ИЗМЕРЕНО" in why, why
    #: Обратная половина — настоящий сосед принимается.
    good, why_good = ticc._neighbour(_ROOT / "scripts")
    assert good is not None, why_good


def test_main_keeps_an_unnamed_context_unnamed(tmp_path, capsys):
    """`main` БЕЗ флагов контекста оставляет его НЕ НАЗВАННЫМ, а не `False`.

    ⚠️ Эта сцена появилась ПОСЛЕ прогона: мутация M17 первого прогона #1533
    схлопнула трёхзначный вход в двузначный (`{k: getattr(args, …) == "1"}`,
    то есть «НЕ НАЗВАН» стало `False`) и **ВЫЖИЛА** — ни одна сцена не вела
    прибор ЧЕРЕЗ `main`, все звали `context_arguments` напрямую. Дыра СЦЕН,
    а не дефект кода (урок #1202/#1217/#1385/#1407): проводку входа обязана
    мерить сцена, идущая той же дорогой, что живой зов.
    """
    root, pages = _fake_tree(tmp_path)
    rc = ticc.main(["--repo-root", str(root),
                    "--delivery-module", "fake_delivery.py",
                    "--payload", "pages/*.md",
                    "--no-differential", "--json"])
    report = json.loads(capsys.readouterr().out)
    assert report["door_context"] == {}, report["door_context"]
    assert "НЕ НАЗВАН" in report["door_context_whence"], \
        report["door_context_whence"]
    #: Обратная половина: НАЗВАННЫЙ контекст печатается КАК НАЗВАННЫЙ, и
    #: значение `0` входом ЯВЛЯЕТСЯ — иначе «названо False» и «не названо»
    #: снова слиплись бы.
    ticc.main(["--repo-root", str(root),
               "--delivery-module", "fake_delivery.py",
               "--payload", "pages/*.md",
               "--door-autonomous", "0",
               "--no-differential", "--json"])
    named = json.loads(capsys.readouterr().out)
    assert named["door_context"] == {"autonomous": False}, named["door_context"]
    assert named["door_context_whence"].startswith("ВХОД"), \
        named["door_context_whence"]
    assert rc is not None


def test_the_context_axis_discriminates_on_the_real_door(tmp_path):
    """Ось РАЗЛИЧАЕТ, а не отвечает нулём всегда — на НАСТОЯЩЕЙ двери.

    Замер #1533 на живом `owner_gate_verdict`: из четырёх контекстов сторожа
    взводит РОВНО один (autonomous ∧ ¬verified) — это и есть семантика
    интерлока. Мера, отвечающая одинаково на все четыре, об этой двери не
    говорит ничего.
    """
    mod = _ctx_neighbour()
    live = (_ROOT / "push_to_github.py").read_text(encoding="utf-8")
    seen = {}
    for autonomous in (True, False):
        for verified in (True, False):
            got = mod.context_arguments(live, "owner_gate_verdict",
                                        {"autonomous": autonomous,
                                         "verified": verified})
            assert got["state"] == "named", got
            seen[(autonomous, verified)] = got["kwargs"]
    assert seen[(True, False)] == {"autonomous": True, "verified": False}, seen
    #: И живая дверь ДЕЙСТВИТЕЛЬНО читает обе переменные — иначе сцена
    #: утверждала бы о двери, которой нет.
    declared = mod.declared_context_params(live, "owner_gate_verdict")
    assert declared["state"] == "declared", declared
    assert declared["env"] == ["SPA_AUTONOMOUS", "SPA_SITE_PUSH_VERIFIED"], \
        declared
    assert set(declared["params"]) == {"autonomous", "verified"}, declared


# ─── ГЛУБИНА вопроса о контексте — ВХОД читателя оси, и ВЫБОР ПЕЧАТАЕТСЯ ───
#
# Ось живёт у СОСЕДА (ADR-1313/#1534: пробы оси — у её ПРОИЗВОДИТЕЛЯ), а здесь
# судится ровно ПРОВОДКА: дошёл ли вход до соседа и до РЕБЁНКА дифференциала.
# Не дойди он ребёнку — родитель и ребёнок спросили бы о двери РАЗНЫЕ вопросы,
# и половины дифференциала сошлись бы по разным утверждениям (дословно урок
# «половина инъекции — та же бомба»).


def test_the_context_depth_default_comes_from_the_neighbour_and_is_printed(tmp_path):
    """Умолчание глубины — СОСЕДА, и оно НАПЕЧАТАНО вместе с родом выбора."""
    root, _pages = _fake_tree(tmp_path, pages=4)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--no-differential"])
    neighbour = _ctx_neighbour()
    assert (f"глубина вопроса о контексте: {neighbour.CONTEXT_MAX_HOPS} хоп(ов) "
            "(умолчание соседа-прибора)") in got.stdout, got.stdout


def test_a_named_context_depth_is_printed_as_an_input(tmp_path):
    """Названная глубина печатается КАК ВХОД — иначе читатель не узнает, чей ответ."""
    root, _pages = _fake_tree(tmp_path, pages=4)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--no-differential", "--context-depth", "0", "--json"])
    data = json.loads(got.stdout)
    assert data["context_depth"] == 0, data
    assert data["context_depth_whence"] == "ВХОД", data


def test_the_depth_reaches_the_neighbour_and_the_child(tmp_path):
    """ПРОВОДКА: глубина едет И соседу (зов оси), И ребёнку (argv).

    Меряется AST, а не чтением глазами: подстрока нашлась бы в докстринге, а
    вопрос — ПЕРЕДАЁТСЯ ли значение.
    """
    import ast as _ast
    src = _SCRIPT.read_text(encoding="utf-8")
    tree = _ast.parse(src)
    measure = next(n for n in _ast.walk(tree)
                   if isinstance(n, _ast.FunctionDef) and n.name == "measure")
    axis = [n for n in _ast.walk(measure)
            if isinstance(n, _ast.Call)
            and _ast.unparse(n.func).endswith("context_arguments")]
    assert len(axis) == 1, [_ast.unparse(n) for n in axis]
    assert "context_depth" in _ast.unparse(axis[0]), _ast.unparse(axis[0])

    child = next(n for n in _ast.walk(tree)
                 if isinstance(n, _ast.FunctionDef)
                 and n.name == "_child_tree_counts")
    body = _ast.unparse(child)
    assert "--context-depth" in body, body
    assert "context_depth is None" in body, body


# ---------------------------------------------------------------------------
# ПРОВОДКА ОСИ ВВОЗА (ADR-1352)
#
# Сама ось живёт у СОСЕДА (`import_reach`, `import_axis_tally`), и её пробы —
# в батарее производителя (заказ G1303 п. 20). Здесь судится ровно ПРОВОДКА:
# дошли ли КОРЕНЬ и ГЛУБИНА до соседа и до РЕБЁНКА дифференциала, печатается
# ли ВЫБОР, и — отдельным вопросом — НЕ ПЛАТИТ ли ось на той самой оси,
# которую мерит.


def test_the_import_depth_default_comes_from_the_neighbour_and_is_printed(tmp_path):
    """Умолчание глубины ВВОЗА — СОСЕДА, и оно НАПЕЧАТАНО с родом выбора."""
    root, _pages = _fake_tree(tmp_path, pages=4)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--no-differential"])
    neighbour = _ctx_neighbour()
    assert (f"глубина через ВВОЗ: {neighbour.IMPORT_MAX_HOPS} хоп(ов) "
            "(умолчание соседа-прибора)") in got.stdout, got.stdout


def test_a_named_import_depth_is_printed_as_an_input(tmp_path):
    """Названная глубина ВВОЗА печатается КАК ВХОД.

    Не печатайся род выбора — и читатель не узнал бы, чей ответ перед ним:
    названный предел или умолчание прибора.
    """
    root, _pages = _fake_tree(tmp_path, pages=4)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--no-differential", "--import-depth", "0", "--json"])
    data = json.loads(got.stdout)
    assert data["import_depth"] == 0, data
    assert data["import_depth_whence"] == "ВХОД", data


def test_the_import_depth_and_the_root_reach_the_neighbour_and_the_child():
    """ПРОВОДКА: корень и глубина ввоза едут И соседу, И ребёнку (argv).

    Меряется AST, а не чтением глазами: подстрока нашлась бы в докстринге, а
    вопрос — ПЕРЕДАЁТСЯ ли значение. Не доедь глубина ребёнку — родитель
    раскрывал бы границу модуля, а ребёнок нет, и половины дифференциала
    сошлись бы по РАЗНЫМ утверждениям об одной двери (урок «половина инъекции
    — та же бомба»).
    """
    import ast as _ast
    src = _SCRIPT.read_text(encoding="utf-8")
    tree = _ast.parse(src)
    measure = next(n for n in _ast.walk(tree)
                   if isinstance(n, _ast.FunctionDef) and n.name == "measure")
    axis = [n for n in _ast.walk(measure)
            if isinstance(n, _ast.Call)
            and _ast.unparse(n.func).endswith("context_arguments")]
    assert len(axis) == 1, [_ast.unparse(n) for n in axis]
    call = _ast.unparse(axis[0])
    assert "import_depth" in call, call
    #: КОРЕНЬ — та же половина: без него байты помощника читать нечем, и ось
    #: вернула бы «НЕ ИЗМЕРЕНО» у ВСЕХ дверей при названном дереве.
    assert "root" in call, call

    child = next(n for n in _ast.walk(tree)
                 if isinstance(n, _ast.FunctionDef)
                 and n.name == "_child_tree_counts")
    body = _ast.unparse(child)
    assert "--import-depth" in body, body
    assert "import_depth is None" in body, body


def test_the_axis_does_not_pay_on_the_very_axis_it_measures():
    """Ось ВВОЗА читает файлы помощников ДО обнуления счёта — и это МЕРЯЕТСЯ.

    Дверь, судящая ось, НЕ ВПРАВЕ на ней платить: ``import_reach`` открывает
    байты помощника ЕДИНСТВЕННОЙ посчитанной дверью чтения, и попади эти
    открытия в счёт, прибор приписал бы двери свою собственную цену. Сегодня
    это держит ПОРЯДОК операторов — зов оси стои́т ВЫШЕ ``reset()``, — и
    порядок проверяется по номерам строк, а не по чтению глазами.

    Замер ДО/ПОСЛЕ на двух нетронутых деревьях это подтвердил: все пять осей
    совпали до единицы (чтений 11191, нагрузки 244, обходов 969, порождений
    239, дескрипторов 484), и ни один из 20 вердиктов не сдвинулся.
    """
    import ast as _ast
    #: ПЕРВАЯ половина — ПОСЫЛКА, и без неё проба ВАКУУМНА: порядок
    #: операторов важен ровно потому, что ось ПЛАТИТ посчитанной дверью. На
    #: старых байтах `context_arguments` не открывал ни одного файла, поэтому
    #: тот же порядок не утверждал ничего (замер контроля на старых байтах
    #: #1536: без этой половины проба ЗЕЛЕНА на чистом `origin/main`).
    neighbour = _ctx_neighbour()
    nsrc = Path(neighbour.__file__).read_text(encoding="utf-8")
    reach = [n for n in _ast.walk(_ast.parse(nsrc))
             if isinstance(n, _ast.FunctionDef) and n.name == "import_reach"]
    #: Двери НЕТ ⇒ сказать это ВСЛУХ, а не уронить `StopIteration`: отказ
    #: меры обязан НАЗЫВАТЬ недостающее, иначе читатель получит аварию
    #: разбора вместо находки о коде.
    assert reach, ("у соседа нет двери `import_reach` — ось ввоза не "
                   "раскрывает границу модуля ВОВСЕ")
    pays = {_ast.unparse(n.func) for n in _ast.walk(reach[0])
            if isinstance(n, _ast.Call)}
    assert any(c.endswith("read_text") for c in pays), sorted(pays)

    src = _SCRIPT.read_text(encoding="utf-8")
    measure = next(n for n in _ast.walk(_ast.parse(src))
                   if isinstance(n, _ast.FunctionDef) and n.name == "measure")
    axis = next(n for n in _ast.walk(measure)
                if isinstance(n, _ast.Call)
                and _ast.unparse(n.func).endswith("context_arguments"))
    resets = [n for n in _ast.walk(measure)
              if isinstance(n, _ast.Call) and _ast.unparse(n.func) == "reset"]
    assert resets, "обнуления счёта в `measure` нет вовсе"
    after = [n for n in resets if n.lineno > axis.lineno]
    assert after, (f"ни одно `reset()` не стои́т ПОСЛЕ зова оси "
                   f"(строка оси {axis.lineno}, обнуления "
                   f"{[n.lineno for n in resets]})")


def test_the_report_prints_how_many_helpers_the_import_axis_opened(tmp_path):
    """Печатается ЧИСЛО раскрытых помощников, а не один вердикт.

    «Чтений окружения нет» у оси, не раскрывшей НИ ОДНОГО помощника, не
    утверждает ничего — это вакуум, а не замер нуля (урок «ветка третьего
    исхода может быть НЕДОСТИЖИМА»). Поэтому число есть ЧАСТЬ ответа, и
    строка обязана его нести.
    """
    root, _pages = _fake_tree(tmp_path, pages=4)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--no-differential"])
    assert "ось ВВОЗА: раскрыто помощников" in got.stdout, got.stdout
    assert "слабая ось (ВЕРХНЯЯ граница, вердиктом НЕ движет)" in got.stdout, \
        got.stdout
    assert "НЕ ИЗМЕРЕНО ввозов" in got.stdout, got.stdout


def test_the_reader_does_not_recount_the_tally_itself():
    """Сводку оси читатель НЕ ПЕРЕСЧИТЫВАЕТ — он берёт её у соседа.

    Посчитай он сам — мест, производящих это число, стало бы ДВА, и разойдись
    они, «помощников 0» у одного читалось бы замером нуля (дословно урок
    ADR-1073 о второй копии разбора).
    """
    import ast as _ast
    src = _SCRIPT.read_text(encoding="utf-8")
    measure = next(n for n in _ast.walk(_ast.parse(src))
                   if isinstance(n, _ast.FunctionDef) and n.name == "measure")
    body = _ast.unparse(measure)
    assert 'ctx.get(\'imports\'' in body or 'ctx.get("imports"' in body, body
    #: И своей двери разбора ввоза у читателя нет НИ ОДНОЙ.
    called = {_ast.unparse(n.func) for n in _ast.walk(_ast.parse(src))
              if isinstance(n, _ast.Call)}
    assert "import_reach" not in called, sorted(
        c for c in called if "import" in c)


def test_an_unasked_import_axis_prints_its_reason_in_the_report(tmp_path):
    """Ось НЕ СПРОШЕНА ⇒ отчёт печатает ПРИЧИНУ, а не молчит строкой нулей.

    ⚠️ **Сцена дописана по ВЫЖИВШЕЙ мутации** (#1536, M23): прежние пробы
    этой строки читали `--json`, поэтому ветка печати причины не исполнялась
    ни разу, и мутация, снимавшая её, ВЫЖИВАЛА при зелёном наборе.

    Без причины строка «раскрыто помощников 0» неотличима от ЗАМЕРА НУЛЯ —
    ровно та подмена, против которой ось и написана (инв. #17).
    """
    root, _pages = _fake_tree(tmp_path, pages=4)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--no-differential", "--import-depth", "0"])
    assert "ось НЕ СПРОШЕНА у" in got.stdout, got.stdout
    assert "НЕ ИЗМЕРЕНО" in got.stdout, got.stdout
    #: Обратная половина: на умолчании ось СПРОШЕНА, и этой строки НЕТ —
    #: иначе проба зачла бы находкой любой прогон.
    asked = _cli(["--repo-root", str(root), "--delivery-module",
                  "fake_delivery.py", "--payload", "pages/*.md",
                  "--no-differential"])
    assert "ось НЕ СПРОШЕНА у" not in asked.stdout, asked.stdout


def test_the_report_prints_the_named_unopened_import_form(tmp_path):
    """Печатается РОД «форма не раскрывается, имени в дереве НЕТ» (ADR-1353).

    Родов у оси ввоза стало два, и схлопывать их в одно число нельзя: имя,
    которого в дереве нет, есть ЗАМЕР (байтов нет — читать нечего), а имя,
    разрешающееся в файл дерева, есть НЕ ИЗМЕРЕНО. Напечатай читатель одну
    сумму — починка «ввоз стал stdlib-ным» читалась бы как нерешённая.

    Обратная половина — проба ниже: число берётся у ЕДИНСТВЕННОЙ двери
    сводки, а не считается читателем заново.
    """
    root, _pages = _fake_tree(tmp_path, pages=4)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--no-differential"])
    assert "форма ввоза НЕ раскрывается, РАЗНЫХ имён в дереве НЕТ" in \
        got.stdout, got.stdout
    assert "(ЗАМЕР, не долг)" in got.stdout, got.stdout
    #: И род остаётся ОТДЕЛЬНЫМ от «НЕ ИЗМЕРЕНО ввозов»: оба в строке.
    assert "НЕ ИЗМЕРЕНО ввозов" in got.stdout, got.stdout


def test_the_reader_takes_the_unopened_count_from_the_single_tally_door():
    """Число названных форм читатель БЕРЁТ у сводки, а не считает сам.

    Своя копия счёта означала бы два места, производящих одно число; разойдись
    они — «названных форм 0» у читателя читалось бы замером нуля при
    непустом ответе двери (дословно урок ADR-1073 о второй копии разбора).
    """
    import ast as _ast
    src = _SCRIPT.read_text(encoding="utf-8")
    tree = _ast.parse(src)
    #: Читатель обязан СПРАШИВАТЬ ключ `unopened`, а не строить его.
    assert "'unopened'" in src or '"unopened"' in src, "ключ рода не читается"
    for node in _ast.walk(tree):
        if (isinstance(node, _ast.Call)
                and _ast.unparse(node.func).endswith("import_forms")):
            raise AssertionError("у читателя своя дверь разбора формы ввоза")


def test_the_report_carries_the_union_not_a_sum_over_doors(tmp_path):
    """Отчёт несёт ОБЪЕДИНЕНИЕ имён, посчитанное дверью СОСЕДА.

    Сумма сводок по дверям докладывала бы о числе ДВЕРЕЙ под видом числа
    ИМЁН (замер #1537 на живом охвате: 240 против 23). Число обязано приходить
    из отчёта, а не складываться в строке печати.
    """
    root, _pages = _fake_tree(tmp_path, pages=4)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--no-differential", "--json"])
    import json as _json
    report = _json.loads(got.stdout)
    assert "imports_union" in report, sorted(report)
    union = report["imports_union"]
    assert set(union) >= {"asked", "doors", "unopened"}, union
    #: И печать берёт ИМЕННО его, а не сумму: слово «РАЗНЫХ» в строке.
    shown = _cli(["--repo-root", str(root), "--delivery-module",
                  "fake_delivery.py", "--payload", "pages/*.md",
                  "--no-differential"])
    assert "РАЗНЫХ имён в дереве НЕТ" in shown.stdout, shown.stdout

_TWO_KINDS_DELIVERY = """
import os
from pathlib import Path


def pin_delivery_bytes(file_args, allow_drift=False, runner_file=None):
    return {"taken": True}


def enforce_delivery_imports_stdlib(file_args: list, allow=False, runner_file=None,
                                    branch="main"):
    import fnmatch
    return bool(fnmatch and file_args)


def enforce_delivery_imports_a_tree_module(file_args: list, allow=False,
                                           runner_file=None, branch="main"):
    import helper_in_tree
    return bool(helper_in_tree and file_args)
"""


def test_the_two_kinds_stay_two_numbers_and_do_not_collapse(tmp_path):
    """ЗАМЕР и НЕ ИЗМЕРЕНО печатаются ДВУМЯ числами, а не одной суммой.

    ⚠️ **Сцена дописана по ВЫЖИВШЕЙ мутации** (#1537, M24): прежние пробы этой
    строки утверждали только НАЛИЧИЕ обоих ЯРЛЫКОВ, поэтому мутация, сложившая
    два рода в одно число, ВЫЖИВАЛА — при зелёном наборе. Это была ДЫРА СЦЕН,
    а не эквивалентный мутант: утверждение «родов два» настоящее, и его никто
    не проверял.

    Различает их сцена, где оба рода НЕПУСТЫ и РАЗНЫ: одна дверь ввозит stdlib
    (род ЗАМЕР), вторая — модуль, лежащий В ДЕРЕВЕ (род НЕ ИЗМЕРЕНО). Схлопни
    читатель их — напечатанное число ЗАМЕРА перестало бы совпадать с
    `imports_union` отчёта.
    """
    root = tmp_path / "tree"
    (root / "pages").mkdir(parents=True)
    page = root / "pages" / "0.md"
    page.write_text("x", encoding="utf-8")
    (root / "helper_in_tree.py").write_text("V = 1\n", encoding="utf-8")
    (root / "fake_delivery.py").write_text(_TWO_KINDS_DELIVERY, encoding="utf-8")

    args = ["--repo-root", str(root), "--delivery-module", "fake_delivery.py",
            "--payload", "pages/*.md", "--no-differential"]
    import json as _json
    report = _json.loads(_cli(args + ["--json"]).stdout)
    union = (report.get("imports_union") or {}).get("unopened")
    unresolved = sum((r.get("imports") or {}).get("unresolved", 0)
                     for r in (report.get("rows") or []))
    #: Сцена обязана РАЗЛИЧАТЬ: оба рода непусты, и сумма НЕ равна союзу.
    assert union and union > 0, report.get("imports_union")
    assert unresolved > 0, report
    assert union + unresolved != union, "сцена не различает схлопывание"

    shown = _cli(args).stdout
    assert f"(ЗАМЕР, не долг) {union} ·" in shown, shown
    assert f"НЕ ИЗМЕРЕНО ввозов {unresolved}" in shown, shown
    #: И обратная половина: сумма в строке НЕ стои́т ни на одном из двух мест.
    assert f"(ЗАМЕР, не долг) {union + unresolved} ·" not in shown, shown


# ──────────────────── ось ЗАПИСЕЙ: что ребёнок ОТДАЛ ─────────────────────────
#
# Ось ПОРОЖДЕНИЯ считает ЗОВЫ, и один `git ls-remote` в ней неотличим от одного
# `git ls-tree -r`: у обеих дверей «перечисляющих 1». Это дословно тот дефект,
# который ADR-1357 закрыл у оси ОБХОДА, и его вторая половина, названная тем же
# решением вслух («порождение — по-прежнему зовами»). Каждая проба ниже —
# ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: сцена воспроизводит состояние, ради которого ось
# написана, И обратную половину, где ось обязана МОЛЧАТЬ.


def _measured(tmp_path, **kw):
    """Замер фальшивого дерева С ДИФФЕРЕНЦИАЛОМ → строки по дверям."""
    root, pages = _fake_tree(tmp_path, **kw)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    return got, _rows(got), root, pages


def test_one_enumerating_spawn_can_hand_over_many_records(tmp_path):
    """ПРЕДМЕТ ОСИ: ось ПОРОЖДЕНИЯ двух таких дверей НЕ РАЗЛИЧАЕТ.

    У обеих РОВНО одно перечисляющее порождение. Одна получила двадцать
    записей, другая — ни одной, и до оси записей это были ОДИНАКОВЫЕ двери.
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    many = rows["enforce_delivery_asks_a_child_for_many_records"]
    none = rows["enforce_delivery_asks_a_child_to_enumerate"]
    #: ОСЬ ПОРОЖДЕНИЯ их НЕ РАЗЛИЧАЕТ — это и есть предмет.
    assert many["spawn_enum"] == none["spawn_enum"] == 1, (many, none)
    #: ОСЬ ЗАПИСЕЙ различает.
    assert many["child_records"] == 20, many
    assert none["child_records"] == 0, none
    assert many["records_kind"] == "child_records", many
    assert none["records_kind"] == "no_records", none


def test_records_growing_with_the_payload_are_not_the_subject(tmp_path):
    """ОБРАТНАЯ половина: записи растут вместе с набором — это не предмет."""
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_asks_a_child_for_records_per_page"]
    assert row["child_records"] > row["child_records_half"], row
    assert row["records_kind"] == "records_scaled", row


def test_a_child_that_handed_nothing_is_a_measured_zero_apart_from_no_child(
        tmp_path):
    """Родов ЗАМЕРА НУЛЯ ДВА, и второй в первый НЕ схлопывается."""
    _got, rows, _root, _pages = _measured(tmp_path)
    #: Ребёнок ПЕРЕЧИСЛЯЛ и записей НЕ ОТДАЛ.
    assert rows["enforce_delivery_asks_a_child_to_enumerate"]["records_kind"] \
        == "no_records"
    #: Перечисляющего ребёнка не было ВОВСЕ — ДРУГОЙ род: слей их, и «чужой
    #: процесс не перечисляет» стало бы неотличимо от находки «перечисляет, а
    #: цены у этого нет», ради которой ось и написана.
    assert rows["enforce_delivery_asks_a_child_one_point_question"][
        "records_kind"] == "no_child_enum"
    assert rows["enforce_delivery_silent"]["records_kind"] == "no_child_enum"


def test_an_undeclared_stream_form_is_unmeasured_not_zero_records(tmp_path):
    """Форма, которой перечень не объявил, — ТРЕТИЙ ИСХОД, а не ноль."""
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_asks_a_child_of_an_undeclared_form"]
    assert row["spawn_enum"] == 1 and row["records_unknown_form"] == 1, row
    assert row["records_kind"] == "unmeasured", row
    assert "форма потока НЕ ОБЪЯВЛЕНА" in row["records_why"], row


def test_an_uncaptured_stream_is_unmeasured_not_zero_records(tmp_path):
    """Поток, который дверь НЕ ЗАХВАТИЛА, — НЕ ИЗМЕРЕНО с причиной."""
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_asks_a_child_without_capturing"]
    assert row["records_uncaptured"] == 1 and row["records_counted"] == 0, row
    assert row["records_kind"] == "unmeasured", row
    assert "НЕ ЗАХВАТИЛО" in row["records_why"], row


def test_a_stream_that_is_not_a_tar_is_unmeasured_not_zero_records(tmp_path):
    """Форма ОБЪЯВЛЕНА, а поток разбору не поддался — тоже третий исход."""
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_hands_a_child_a_broken_tar"]
    assert row["records_unreadable"] == 1, row
    assert row["records_kind"] == "unmeasured", row
    assert "разбору не поддал" in row["records_why"], row


def test_a_channel_the_door_reads_itself_is_unmeasured(tmp_path):
    """Перечисляющее порождение МИМО посчитанной двери вывода — НЕ ИЗМЕРЕНО.

    Дословно урок ADR-1357 п. 4: исход, не объявленный НИ РАЗУ при непустом
    числе зовов, обращает ось в НЕ ИЗМЕРЕНО — разница «зовов − наблюдений» и
    есть ровно та цена, о которой ось молчала бы.
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_reads_the_channel_itself"]
    assert row["spawn_enum"] == 1, row
    assert row["records_counted"] == 0, row
    assert row["records_kind"] == "unmeasured", row
    assert "НЕ ПРОШЛО посчитанную дверь вывода" in row["records_why"], row


def test_the_records_axis_is_unmeasured_when_nobody_asked_it():
    """«Ось НЕ СПРОШЕНА» отличимо от «записей ноль»."""
    kind, why = ticc.records_verdict_for(0, 0, 1, 0, 0, 0, 0, 8, 4, 8, "ok",
                                         asked=False)
    assert kind == "unmeasured" and "НЕ СПРОШЕНА" in why, (kind, why)


def test_a_spawn_without_a_pedigree_is_unmeasured_not_zero():
    """Порождение без РОДОСЛОВНОЙ — третий исход, а не ноль записей."""
    kind, why = ticc.records_verdict_for(0, 0, 1, 0, 0, 0, 0, 8, 4, 8, "ok",
                                         unseen=1)
    assert kind == "unmeasured" and "БЕЗ РОДОСЛОВНОЙ" in why, (kind, why)


def test_the_records_axis_shares_the_read_threshold_and_not_the_spawn_one():
    """Запись есть ПЕРЕЧИСЛЕННЫЙ ОБЪЕКТ — та же единица, что у оси чтения.

    У оси ПОРОЖДЕНИЯ единица другая (зов, проходящий вершину ЦЕЛИКОМ), и порог
    у неё свой (`--spawn-min`, умолчание 1). Возьми ось записей его — и
    двадцать записей, объяснимых набором, стали бы находкой.
    """
    #: 20 записей при пороге ЧТЕНИЯ 40 — НЕ предмет…
    assert ticc.records_verdict_for(20, 20, 1, 1, 0, 0, 0, 8, 4, 40,
                                    "ok")[0] == "records_scaled"
    #: …и предмет при пороге 8.
    assert ticc.records_verdict_for(20, 20, 1, 1, 0, 0, 0, 8, 4, 8,
                                    "ok")[0] == "child_records"


def test_the_records_axis_is_unmeasured_without_the_differential():
    """По ОДНОЙ точке «от набора не зависит» и «растёт с ним» НЕРАЗЛИЧИМЫ."""
    kind, why = ticc.records_verdict_for(20, None, 1, 1, 0, 0, 0, 8, None, 8,
                                         "ok")
    assert kind == "unmeasured" and "дифференциал ЗАПИСЕЙ НЕ СНЯТ" in why, why


def test_a_missing_output_door_mutes_the_records_axis_and_not_the_spawn_one():
    """Пропажа двери ВЫВОДА гасит СВОЮ ось и НЕ ТРОГАЕТ соседнюю.

    Счёт ЗОВОВ при отсутствующем ``communicate`` остаётся верным, и погасить
    его значило бы покраснеть на ВЕРНОМ состоянии (урок ADR-1073).
    """
    kind, why = ticc.records_verdict_for(0, 0, 1, 0, 0, 0, 0, 8, 4, 8, "ok",
                                         doors_missing=("нет двери",))
    assert kind == "unmeasured" and "двери ВЫВОДА" in why, (kind, why)
    #: Ось ПОРОЖДЕНИЯ той же пропажей НЕ гасится.
    assert ticc.spawn_verdict_for(1, 1, 0, 8, 4, 1, "ok")[0] == "child_enum"


def test_a_raised_door_says_nothing_about_records():
    """Состояние двери ВЫШЕ счёта: упавшая дверь о записях не говорит."""
    assert ticc.records_verdict_for(20, 20, 1, 1, 0, 0, 0, 8, 4, 8,
                                    "raised")[0] == "unmeasured"


def test_the_output_door_is_put_back_after_the_measure(tmp_path):
    """Подмена двери ВЫВОДА снимается ОДИН раз и в `finally`."""
    before = subprocess.Popen.communicate
    _measured(tmp_path)
    assert subprocess.Popen.communicate is before


def test_the_child_measurement_carries_the_records_axis_too(tmp_path):
    """Вези четыре оси из пяти — и у пятой останется ОДНА точка.

    Ключ обязан ДОЕХАТЬ НЕПУСТЫМ у двери, чей ребёнок отдал двадцать записей:
    ключ, приехавший нулём, означал бы, что ось везут, а не меряют.
    """
    root, pages = _fake_tree(tmp_path)
    counts, why = ticc._child_tree_counts(root, "fake_delivery.py",
                                          ticc.half_payload(pages))
    assert counts is not None, why
    seen = counts["enforce_delivery_asks_a_child_for_many_records"]
    assert seen["child_records"] == 20, seen


def test_a_records_subject_alone_yields_one_not_zero():
    """Код возврата спрашивает и ПЯТУЮ ось: иначе предмет вернул бы 0."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_child_enum",
                        "records_kind": "child_records"}]}
    assert ticc.exit_code_for(report) == ticc.FOUND_EXIT


def test_an_unmeasured_records_axis_alone_yields_two_not_zero():
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_child_enum",
                        "records_kind": "unmeasured"}]}
    assert ticc.exit_code_for(report) == ticc.UNMEASURED_EXIT


def test_a_clean_five_of_axes_still_yields_zero():
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "payload_only",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_child_enum",
                        "records_kind": "no_child_enum"}]}
    assert ticc.exit_code_for(report) == ticc.CLEAN_EXIT


def test_the_report_names_the_records_kind_of_every_door(tmp_path):
    """Отчёт печатает счёт, ИСХОДЫ и состав — «записей 0» без них немо."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "threshold": len(pages), "spawn_min": 1,
                "spawn_min_whence": "умолчание = 1 зов"})
    got = ticc.apply_differential(got, root, "fake_delivery.py", pages,
                                  len(pages), 1)
    rows = _rows(got)
    shown = ticc.render(got)
    assert "дверь ВЫВОДА посчитана: " + ticc.RECORD_DOOR[0] in shown
    assert "итог по родам ЗАПИСЕЙ:" in shown
    assert "записей от ребёнка 20 (на половине 20)" in shown, shown
    assert "по оси ЗАПИСЕЙ" in shown
    #: Ярлык спрашивается В СВОЕЙ ПОЗИЦИИ (в скобках у строки двери), а не
    #: «где-нибудь в тексте» — урок #1407 о голове сообщения.
    assert f"[{ticc._RECORDS_LABEL['child_records']}]" in shown, shown
    many = rows["enforce_delivery_asks_a_child_for_many_records"]
    assert many["record_labels"], many
    #: Состав печатается ПОИМЁННО: «записей 20» без состава не отличить от
    #: «записей 20 ОДНИМ зовом», а это РАЗНЫЕ утверждения (урок ADR-1342).
    assert "записи по зовам:" in shown, shown
    #: Ярлык пятой оси не должен быть ПОДСТРОКОЙ ярлыка соседней — иначе проба
    #: на его присутствие станет тавтологией.
    for other in (ticc._LABEL["tree_index"], ticc._WALK_LABEL["tree_walk"],
                  ticc._NAMES_LABEL["tree_names"],
                  ticc._SPAWN_LABEL["child_enum"]):
        assert ticc._RECORDS_LABEL["child_records"] not in other, other


def test_the_axis_does_not_pay_on_the_axis_it_measures(tmp_path):
    """Разбор потока не добавляет ни чтения, ни обхода, ни порождения.

    Поток УЖЕ прочитан дверью и лежит у неё в памяти; открой мера его заново —
    каждый спрошенный ребёнок прибавлял бы прибору чтение ВНЕ набора, то есть
    мера ДВИГАЛА БЫ ЧУЖОЕ ЧИСЛО (дословно урок ADR-1346).
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    many = rows["enforce_delivery_asks_a_child_for_many_records"]
    assert many["child_records"] == 20, many
    assert many["tree"] == 0 and many["walks"] == 0, many
    assert many["spawns"] == 1, many


def test_the_measure_hands_the_whole_stream_back_to_the_door(tmp_path):
    """Наблюдение идёт по ОТДАННОМУ значению — дверь получает поток ЦЕЛИКОМ.

    Прочитай мера канал сама — ребёнок отдал бы двери ПУСТОТУ, то есть мера
    сломала бы измеряемое (дословно `len(list(it))` у оси имён).
    """
    seen = {}

    def observe(_proc, _given, _out):
        seen["observed"] = True

    restore, named, missing = ticc.install_record_counter(observe)
    try:
        assert named and not missing, (named, missing)
        got = subprocess.run([sys.executable, "-c",
                              "print('a'); print('b')"], capture_output=True,
                             text=True)
    finally:
        restore()
    assert seen.get("observed") is True
    assert got.stdout.splitlines() == ["a", "b"], got.stdout


def test_the_tar_form_is_counted_by_the_stdlib_door(tmp_path):
    """Своего разборщика `tar` нет НИ ОДНОЙ строки — сверка с `tarfile`."""
    import io as _io
    import tarfile as _tarfile
    buf = _io.BytesIO()
    with _tarfile.open(fileobj=buf, mode="w") as tf:
        for i in range(5):
            info = _tarfile.TarInfo(f"m{i}")
            info.size = 0
            tf.addfile(info)
    blob = buf.getvalue()
    with _tarfile.open(fileobj=_io.BytesIO(blob)) as tf:
        reference = len(tf.getmembers())
    got, why = ticc.count_tar_members(blob)
    assert got == reference == 5, (got, reference, why)
    #: И обратная половина: не-`tar` есть ТРЕТИЙ исход, а не ноль записей.
    broken, why = ticc.count_tar_members(b"definitely not a tar")
    assert broken is None and "не разобран как `tar`" in why, why


def test_the_form_door_reads_the_operand_and_not_the_program_name():
    """Имя программы НИЧЕГО не решает само — род берётся у ПЕРЕДАННОГО."""
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    gs = mod._git_subcommand
    #: `tar` С ключом распаковки — поток на ВХОДЕ…
    assert ticc.child_record_form(["tar", "-x", "-C", "/tmp"], gs)[0] \
        == ticc.FORM_TAR_IN
    #: …а он же БЕЗ ключа — форма НЕ ОБЪЯВЛЕНА, и это не ноль.
    assert ticc.child_record_form(["tar", "-c", "."], gs)[0] \
        == ticc.FORM_UNKNOWN
    #: Перечисляющая подкоманда `git`, чья СТРОКА записью не является.
    assert ticc.child_record_form(["git", "log", "--oneline"], gs)[0] \
        == ticc.FORM_UNKNOWN
    assert ticc.child_record_form(["git", "ls-tree", "-r", "x"], gs)[0] \
        == ticc.FORM_LINES
    assert ticc.child_record_form(["git", "archive", "x"], gs)[0] \
        == ticc.FORM_TAR_OUT


def test_the_tar_stream_is_taken_from_the_input_and_not_the_output():
    """У `tar -x` поток лежит НА ВХОДЕ, и спросить не ту сторону — ноль.

    `tar` пишет в stdout НИЧЕГО и при этом проходит архив целиком: возьми мера
    выход — получила бы ЗАМЕР НУЛЯ у процесса, перечислившего весь архив.
    """
    import io as _io
    import tarfile as _tarfile
    buf = _io.BytesIO()
    with _tarfile.open(fileobj=buf, mode="w") as tf:
        info = _tarfile.TarInfo("one")
        info.size = 0
        tf.addfile(info)
    blob = buf.getvalue()
    bag = []
    got, outcome = ticc.observe_child_records(
        "tar -x", ticc.FORM_TAR_IN, b"", blob,
        lambda label, **kw: bag.append((label, kw)))
    assert got == 1 and outcome == ticc.REC_COUNTED, (got, outcome)
    #: Обратная половина: та же пара, прочитанная как поток на ВЫХОДЕ, даёт
    #: третий исход, а не единицу.
    got2, outcome2 = ticc.observe_child_records(
        "tar -x", ticc.FORM_TAR_OUT, b"", blob,
        lambda label, **kw: bag.append((label, kw)))
    assert got2 == 0 and outcome2 == ticc.REC_UNREADABLE, (got2, outcome2)


def test_the_tally_is_zeroed_by_the_same_door_that_declares_it(tmp_path):
    """ИСХОДОВ перечисления не бывает БОЛЬШЕ, чем зовов — у КАЖДОЙ двери.

    Положительный контроль настоящей поломки 29.12: при постановке пятой оси
    два ключа исхода выпали из КОПИИ набора в `reset`, и счёт пополз
    НАРАСТАЮЩИМ итогом — 42 исхода при 13 перечислениях, то есть ось имён стала
    отвечать о СОСЕДЯХ двери. Набор ключей объявляет ОДНА дверь
    (`fresh_tally`), и обнуление берёт его ОТТУДА же.
    """
    got, rows, _root, _pages = _measured(tmp_path)
    for name, row in rows.items():
        outcomes = (row.get("names_exhausted", 0)
                    + row.get("names_abandoned", 0)
                    + row.get("names_unwrapped", 0))
        assert outcomes <= row.get("walks", 0), (name, row)
        if not row.get("spawns", 0):
            assert row.get("records_counted", 0) == 0, (name, row)
    #: И прямое утверждение о ЕДИНСТВЕННОЙ двери набора: в `measure` она
    #: зовётся ДВАЖДЫ — на первичный счёт и на обнуление, — а своей копии
    #: словаря ключей там нет НИ ОДНОЙ.
    tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
    body = next(n for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef) and n.name == "measure")
    calls = [n for n in ast.walk(body) if isinstance(n, ast.Call)
             and getattr(n.func, "id", "") == "fresh_tally"]
    assert len(calls) == 2, len(calls)


def test_the_axis_asks_only_the_enumerating_child(tmp_path):
    """Наблюдения ТОЧЕЧНЫХ зовов в счёт не идут, и это НЕСУЩЕЕ правило.

    Сцена различающая: перечисляющий ребёнок канал отдаёт ДВЕРИ (мимо
    посчитанной двери вывода), а точечный через неё проходит. Считай мера и
    точечные — «наблюдений 1» сравнялось бы с «перечисляющих 1», разница
    «зовов − наблюдений» обнулилась бы, и пропущенное наблюдение
    ПЕРЕЧИСЛЕНИЯ стало бы НЕВИДИМЫМ (инв. #17 наизнанку).
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_reads_one_channel_and_asks_one_point"]
    assert row["spawn_enum"] == 1 and row["spawn_point"] == 1, row
    #: Наблюдений РОВНО НОЛЬ: точечный зов прошёл дверь вывода, но осью не
    #: спрашивается вовсе.
    assert row["records_counted"] == 0, row
    assert row["records_kind"] == "unmeasured", row
    assert "НЕ ПРОШЛО посчитанную дверь вывода" in row["records_why"], row


def test_the_lines_form_counts_records_and_not_one_per_stream():
    """Форма «запись на строку» считает ЗАПИСИ, а не потоки и не байты."""
    bag = []
    got, outcome = ticc.observe_child_records(
        "git ls-tree", ticc.FORM_LINES,
        b"a/b.py\nc/d.py\ne/f.py\n", None,
        lambda label, **kw: bag.append((label, kw)))
    assert got == 3 and outcome == ticc.REC_COUNTED, (got, outcome, bag)
    #: Счёт и ИСХОД идут РАЗНЫМИ ключами: сложи их — и «три записи» стало бы
    #: неотличимо от «три наблюдения».
    assert bag[-1][1] == {"got": 3, ticc.REC_COUNTED: 1}, bag
    #: ЗАМЕР НУЛЯ отличим от третьего исхода: поток пуст, форма известна.
    empty, outcome2 = ticc.observe_child_records(
        "git ls-tree", ticc.FORM_LINES, b"", None,
        lambda label, **kw: bag.append((label, kw)))
    assert empty == 0 and outcome2 == ticc.REC_COUNTED, (empty, outcome2)


def test_an_undecodable_line_stream_is_unmeasured_not_zero_records():
    """Байты, которые не декодируются, — третий исход, а не ноль записей."""
    bag = []
    got, outcome = ticc.observe_child_records(
        "git ls-tree", ticc.FORM_LINES, b"\xff\xfe not utf-8", None,
        lambda label, **kw: bag.append((label, kw)))
    assert got == 0 and outcome == ticc.REC_UNREADABLE, (got, outcome, bag)
    assert bag[-1][1] == {ticc.REC_UNREADABLE: 1}, bag


def test_a_missing_output_door_is_a_third_outcome_not_a_zero():
    """«Умеет ли прибор посчитать ЗАПИСИ» — отдельный вопрос, и «нет» не ноль.

    Пропажу обязан НАЗВАТЬ сам установщик: доложи он «дверь на месте», и счёт
    записей стал бы НИЖНЕЙ ГРАНИЦЕЙ под видом счёта, а ошибка пошла бы в
    сторону «чисто» (дословный урок `pyflakes`).
    """
    holders = dict(ticc._DOOR_HOLDERS)
    saved = ticc.RECORD_DOOR

    class Bare:
        pass

    try:
        ticc._DOOR_HOLDERS["probe"] = Bare
        ticc.RECORD_DOOR = ("probe.Nothing", "probe.Nothing", "communicate")
        restore, named, missing = ticc.install_record_counter(
            lambda _p, _g, _o: None)
        restore()
        assert named == [] and len(missing) == 1, (named, missing)
        assert "носителя" in missing[0], missing
    finally:
        ticc.RECORD_DOOR = saved
        ticc._DOOR_HOLDERS.clear()
        ticc._DOOR_HOLDERS.update(holders)


def test_an_unparsed_spawn_mutes_the_records_axis_too(tmp_path):
    """НЕ РАЗОБРАННОЕ порождение гасит и ось ЗАПИСЕЙ, а не только соседнюю.

    Перечислял ли тот ребёнок, мера не знает; оставь ось измеренной — и счёт
    записей стал бы НИЖНЕЙ ГРАНИЦЕЙ под видом счёта, то есть пятая ось
    повторила бы ровно тот дефект, против которого написана (инв. #17).
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_asks_a_stranger"]
    assert row["spawn_unparsed"] == 1 and row["spawn_enum"] == 0, row
    assert row["records_kind"] == "unmeasured", row
    assert "НЕ РАЗОБРАНО" in row["records_why"], row
    #: И обратная половина у двери, где НЕ РАЗОБРАННЫХ порождений нет: род
    #: остаётся ЗАМЕРОМ НУЛЯ, а не гаснет заодно.
    assert rows["enforce_delivery_silent"]["records_kind"] == "no_child_enum"


# ───────────────────── ШЕСТАЯ ОСЬ: РАЗБОР (ADR-1360) ─────────────────────


def test_the_counted_parse_door_catches_ast_parse_exactly_once():
    """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ на ОДНУ дверь: `ast.parse` идёт ЧЕРЕЗ неё.

    Это замер, а не рассуждение: ``ast.parse`` сама не разбирает ничего — она
    зовёт ``compile(source, filename, mode, PyCF_ONLY_AST)``. Подмени прибор
    ОБЕ, и ОДИН разбор считался бы ДВАЖДЫ (дословный урок ``run``/``Popen``,
    #1517). Проба требует РОВНО одного счёта, поэтому мутация «считать ещё и
    `ast.parse`» её краснит.
    """
    seen = []
    restore, named, missing = ticc.install_parse_counter(
        lambda mode, only_ast, src: seen.append((mode, only_ast)))
    try:
        assert named == [ticc.PARSE_DOOR[0]] and missing == [], (named, missing)
        ast.parse("x = 1")
    finally:
        restore()
    assert len(seen) == 1, seen
    #: И ЛАД прочитан у того зова, который `ast.parse` сделала: флаг
    #: `PyCF_ONLY_AST` стои́т, то есть это разбор РАДИ ДЕРЕВА, а не сборка.
    assert seen[0] == ("exec", True), seen
    #: Возврат двери ПОЛНЫЙ: после восстановления счёт больше не идёт.
    ast.parse("y = 2")
    assert len(seen) == 1, seen


def test_a_real_bytecode_compile_is_counted_apart_from_an_ast_parse():
    """ОБРАТНАЯ ПОЛОВИНА лада: сборка байткода — ДРУГОЕ число, а не то же."""
    seen = []
    restore, _named, _missing = ticc.install_parse_counter(
        lambda mode, only_ast, src: seen.append((mode, only_ast)))
    try:
        compile("z = 3", "<probe>", "exec")
        compile("1 + 1", "<probe>", "eval")
    finally:
        restore()
    assert seen == [("exec", False), ("eval", False)], seen


def test_the_parse_door_is_read_from_keywords_too():
    """Половина наблюдения — та же бомба: `mode=`/`flags=` именованными.

    Мерка, смотрящая только на позицию, назвала бы лад такого зова `exec`
    и «сборкой», то есть соврала бы в ОБЕ стороны на законной форме записи.
    """
    seen = []
    restore, _named, _missing = ticc.install_parse_counter(
        lambda mode, only_ast, src: seen.append((mode, only_ast)))
    try:
        compile("1 + 1", "<probe>", mode="eval",
                flags=ticc.PARSE_ONLY_AST_FLAG)
    finally:
        restore()
    assert seen == [("eval", True)], seen


def test_the_foreign_parse_doors_really_bypass_the_counted_one():
    """ПОЧЕМУ перечень чужих дверей именно такой — это ЗАМЕР, не вкус.

    ``exec``/``eval`` со строкой и ``symtable`` разбирают в C, мимо
    посчитанной двери: счёт у них НОЛЬ. Объяви их своими — и ось молча стала
    бы НИЖНЕЙ ГРАНИЦЕЙ. Обратная половина тут же: ``py_compile.compile``
    и ввоз модуля БЕЗ ``__pycache__`` через дверь ИДУТ, и объявить их чужими
    значило бы погасить ось на ВЕРНОМ состоянии.
    """
    import py_compile
    import symtable

    seen = []
    restore, _named, _missing = ticc.install_parse_counter(
        lambda mode, only_ast, src: seen.append(mode))
    try:
        exec("FOREIGN_PROBE = 1")                       # noqa: S102
        eval("1 + 1")                                   # noqa: S307
        symtable.symtable("w = 4", "<probe>", "exec")
        bypassed = len(seen)
        with tempfile.TemporaryDirectory() as box:
            src = Path(box) / "m.py"
            src.write_text("a = 1\n", encoding="utf-8")
            py_compile.compile(str(src), cfile=str(src) + "c", doraise=True)
        through = len(seen) - bypassed
    finally:
        restore()
    assert bypassed == 0, seen
    assert through == 1, seen
    #: И каждое обойдённое имя ОБЪЯВЛЕНО чужим, а `py_compile` — нет.
    assert {"exec", "eval", "symtable"} <= ticc.FOREIGN_PARSE_DOORS
    assert "compile" not in ticc.FOREIGN_PARSE_DOORS


def test_a_foreign_parse_door_in_the_module_is_unmeasured_not_zero(tmp_path):
    """ЧУЖАЯ дверь разбора в модуле ⇒ ось НЕ ИЗМЕРЕНА с названной причиной."""
    root = tmp_path / "tree"
    root.mkdir()
    (root / "fake_delivery.py").write_text(_FAKE_FOREIGN_PARSE,
                                           encoding="utf-8")
    page = root / "page.md"
    page.write_text("x", encoding="utf-8")
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    got = ticc.measure(root, "fake_delivery.py", [str(page)], mod)
    assert got["outcome"] == "measured", got.get("why")
    assert got["foreign_parse"] == ["exec"], got["foreign_parse"]
    ticc.seal_rows_without_differential(got, threshold=1, pages_full=1)
    row = _rows(got)["enforce_delivery_parses_by_a_foreign_door"]
    assert row["parses_kind"] == "unmeasured", row
    assert "ЧУЖАЯ дверь разбора" in row["parses_why"], row
    #: И причина НЕ ПЕРЕТЕКАЕТ в соседние оси: ось чтения в этой сцене немая
    #: по СВОЕЙ причине (дифференциал не снимался), а не по чужой. Смешай
    #: причины — и читатель чинил бы не ту дверь (урок ADR-1073).
    assert "ЧУЖАЯ дверь разбора" not in (row.get("why") or ""), row
    assert "ЧУЖАЯ дверь разбора" not in (row.get("walk_why") or ""), row


def test_parsing_the_tree_is_counted_apart_from_reading_it(tmp_path):
    """ПРЕДМЕТ ОСИ: дверь, читающая НОЛЬ файлов, разбирает двадцать четыре.

    До ADR-1360 такая дверь выходила по всем пяти осям ЧИСТОЙ: ни одного
    открытия, ни одного обхода, ни одного имени, ни одного порождения, ни
    одной записи — и 55 % её секунд не видел никто.
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_parses_the_tree_sources"]
    assert row["parses"] == 24, row
    #: Ось ЧТЕНИЯ про эту дверь молчит — и молчит ВЕРНО.
    assert row["tree"] == 0 and row["payload"] == 0, row
    assert row["walks"] == 0 and row["spawns"] == 0, row
    assert row["kind"] == "no_file_read", row
    #: А ось РАЗБОРА называет её предметом: постоянная часть 24 при пороге 8.
    assert row["parses_kind"] == "tree_parse", row


def test_a_parse_that_scales_with_the_payload_is_not_the_subject(tmp_path):
    """ОБРАТНАЯ ПОЛОВИНА: разбор ПО НАБОРУ предметом НЕ является.

    Без неё порог «разборов больше нуля» объявил бы предметом гейт ADR-886,
    который обязан разобрать КАЖДУЮ уезжающую страницу, — то есть краснота
    пришла бы на ВЕРНОМ состоянии.
    """
    _got, rows, _root, pages = _measured(tmp_path)
    row = rows["enforce_delivery_parses_once_per_page"]
    assert row["parses"] == len(pages), row
    assert row["parses_half"] == len(ticc.half_payload(pages)), row
    assert row["parses_kind"] == "parse_scaled", row


def test_a_door_that_parses_nothing_is_a_measured_zero(tmp_path):
    """ЗАМЕР НУЛЯ разбора отличим от «не измерено» своим словом."""
    _got, rows, _root, _pages = _measured(tmp_path)
    silent = rows["enforce_delivery_silent"]
    assert silent["parses"] == 0, silent
    assert silent["parses_kind"] == "no_parse", silent
    assert silent["parses_why"] == "", silent


def test_a_raised_door_says_nothing_about_parses(tmp_path):
    """Дверь, поднявшая исключение, о разборе не сказала НИЧЕГО."""
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_raises"]
    assert row["state"] == "raised", row
    assert row["parses_kind"] == "unmeasured", row


def test_the_repeat_is_counted_apart_from_the_parse_count(tmp_path):
    """ПРЕДМЕТ ПОВТОРА — форма ADR-1359, и счётом разборов он НЕ ВЫРАЖАЕТСЯ.

    Две двери сцены разбирают по двенадцать исходников каждая… нет: одна
    разбирает двадцать четыре РАЗНЫХ, другая двенадцать раз, из них ШЕСТЬ —
    повторно. Сложи повтор со счётом — и «разобрала тысячу РАЗНЫХ файлов»
    стало бы неотличимо от «разобрала один файл тысячу раз», а это разные
    дефекты с разной починкой.
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    twice = rows["enforce_delivery_parses_the_same_source_twice"]
    assert twice["parses"] == 12, twice
    assert twice["parse_repeats"] == 6, twice
    #: ОБРАТНАЯ ПОЛОВИНА: у двери, разбирающей РАЗНОЕ, повторов НОЛЬ, и это
    #: замер, а не умолчание, — счёт разборов у неё БОЛЬШЕ.
    distinct = rows["enforce_delivery_parses_the_tree_sources"]
    assert distinct["parses"] == 24 and distinct["parse_repeats"] == 0, distinct


def test_the_two_parse_kinds_are_printed_as_different_numbers(tmp_path):
    """ЛАД разбора: «ради дерева» и «сборка байткода» — РАЗНЫЕ числа."""
    _got, rows, _root, pages = _measured(tmp_path)
    ast_only = rows["enforce_delivery_parses_the_tree_sources"]
    assert ast_only["parse_ast"] == 24 and ast_only["parse_code"] == 0, ast_only
    built = rows["enforce_delivery_compiles_bytecode"]
    assert built["parse_code"] == len(pages), built
    assert built["parse_ast"] == 0, built
    #: Сумма родов равна итогу — иначе один из них считался бы мимо счёта.
    for row in (ast_only, built):
        assert row["parse_ast"] + row["parse_code"] == row["parses"], row


def test_the_parse_modes_are_named(tmp_path):
    """СОСТАВ по ладам — отдельное утверждение, как состав имён по дверям."""
    _got, rows, _root, pages = _measured(tmp_path)
    built = rows["enforce_delivery_compiles_bytecode"]
    assert built["parse_modes"] == {"exec": len(pages)}, built
    assert sum(built["parse_modes"].values()) == built["parses"], built


def test_an_unkeyable_source_is_counted_but_not_called_a_repeat(tmp_path):
    """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ третьего исхода ПОВТОРА на настоящей двери.

    Разбор посчитан (`parses` 1), а повтором НЕ назван: личности у источника
    нет, и выдать «повторов 0» за ответ значило бы объявить нулём
    неизмеренное. Ключ `parse_unkeyed` несёт это СВОИМ числом.
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_parses_an_unkeyable_source"]
    assert row["parses"] == 1, row
    assert row["parse_unkeyed"] == 1, row
    assert row["parse_repeats"] == 0, row
    #: ОБРАТНАЯ ПОЛОВИНА: у двери с хэшируемым источником личность БЕРЁТСЯ,
    #: и `parse_unkeyed` там ЗАМЕР НУЛЯ, а не то же самое число.
    assert rows["enforce_delivery_parses_the_tree_sources"]["parse_unkeyed"] \
        == 0


def test_the_parse_axis_is_unmeasured_when_nobody_asked_it():
    """Ось НЕ СПРОШЕНА — это третий исход, а не «разборов ноль»."""
    kind, why = ticc.parses_verdict_for(0, 0, 8, 4, 8, "ok", (), (),
                                        asked=False)
    assert kind == "unmeasured"
    assert "НЕ СПРОШЕНА" in why


def test_a_missing_parse_door_mutes_the_axis_and_only_it():
    """Пропажа двери счёта — НЕ ИЗМЕРЕНО, и названо САМИМ установщиком."""
    holders = dict(ticc._DOOR_HOLDERS)
    saved = ticc.PARSE_DOOR

    class Bare:
        pass

    try:
        ticc._DOOR_HOLDERS["probe"] = Bare
        ticc.PARSE_DOOR = ("probe.Nothing", "probe.Nothing", "compile")
        restore, named, missing = ticc.install_parse_counter(
            lambda _m, _o, _s: None)
        restore()
        assert named == [] and len(missing) == 1, (named, missing)
        assert "носителя" in missing[0], missing
    finally:
        ticc.PARSE_DOOR = saved
        ticc._DOOR_HOLDERS.clear()
        ticc._DOOR_HOLDERS.update(holders)
    kind, why = ticc.parses_verdict_for(0, 0, 8, 4, 8, "ok",
                                        ("builtins.compile (носителя нет)",))
    assert kind == "unmeasured" and "НИЖНЕЙ ГРАНИЦЕЙ" in why


def test_the_parse_axis_is_unmeasured_without_the_differential():
    """По ОДНОЙ точке «от набора НЕ зависит» и «растёт с ним» НЕРАЗЛИЧИМЫ."""
    kind, why = ticc.parses_verdict_for(24, None, 8, None, 8, "ok")
    assert kind == "unmeasured" and "дифференциал РАЗБОРА НЕ СНЯТ" in why


def test_the_parse_axis_shares_the_read_threshold_and_not_a_second_one():
    """Порог ОБЩИЙ с осью чтения: утверждение класса одно, граница одна.

    Второй порог на то же утверждение означал бы, что мутация любого одного
    выживает; поэтому вход у порога ОДИН (`--tree-min`), и это проверяется
    тем, что род МЕНЯЕТСЯ ровно на его границе.
    """
    assert ticc.parses_verdict_for(24, 24, 8, 4, 8, "ok")[0] == "tree_parse"
    assert ticc.parses_verdict_for(24, 24, 8, 4, 25, "ok")[0] == "parse_small"
    #: Постоянной части нет ВОВСЕ ⇒ третий род, а не «мелочь».
    assert ticc.parses_verdict_for(8, 4, 8, 4, 8, "ok")[0] == "parse_scaled"


def test_a_parse_subject_alone_yields_one_not_zero():
    """Код возврата спрашивает и ШЕСТУЮ ось: иначе предмет вернул бы 0."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_child_enum",
                        "records_kind": "no_child_enum",
                        "parses_kind": "tree_parse"}]}
    assert ticc.exit_code_for(report) == ticc.FOUND_EXIT
    #: ОБРАТНАЯ ПОЛОВИНА: та же строка без предмета разбора — ЧИСТО.
    report["rows"][0]["parses_kind"] = "no_parse"
    assert ticc.exit_code_for(report) == ticc.CLEAN_EXIT
    #: И НЕ ИЗМЕРЕНО шестой оси доезжает до кода 2, а не тонет в чистом.
    report["rows"][0]["parses_kind"] = "unmeasured"
    assert ticc.exit_code_for(report) == ticc.UNMEASURED_EXIT


def test_the_child_measurement_carries_the_parse_axis_too(tmp_path):
    """Ключ `parses` доезжает из дочернего замера НЕПУСТЫМ.

    Не доедет — у оси РАЗБОРА останется одна точка, и род КАЖДОЙ двери станет
    `unmeasured` по вине самой меры. Проба требует непустого числа у той
    двери, которая разбирает по странице: равенство множеству ключей
    утверждает соседняя проба, а НЕПУСТОТУ — эта.
    """
    root, pages = _fake_tree(tmp_path)
    counts, why = ticc._child_tree_counts(root, "fake_delivery.py",
                                          ticc.half_payload(pages))
    assert counts is not None, why
    seen = counts["enforce_delivery_parses_once_per_page"]
    assert seen["parses"] == len(ticc.half_payload(pages)), seen


def test_the_parse_tally_is_zeroed_by_the_door_that_declares_it(tmp_path):
    """Счёт разбора НЕ ПЕРЕТЕКАЕТ из двери в дверь.

    Ключ, выпавший из копии в `reset`, превращает счёт двери в НАРАСТАЮЩИЙ
    ИТОГ по всем предыдущим — то есть ось начинает отвечать о СОСЕДЯХ. Ровно
    так 29.12 поползли `names_exhausted`/`names_abandoned`.
    """
    tally = ticc.fresh_tally()
    for key in ("parses", "parse_ast", "parse_code", "parse_repeats",
                "parse_unkeyed", "parse_modes", "parse_seen"):
        assert key in tally, key
    _got, rows, _root, _pages = _measured(tmp_path)
    #: Дверь, идущая ПОСЛЕ разбирающей, числа соседки не наследует.
    assert rows["enforce_delivery_silent"]["parses"] == 0
    assert rows["enforce_delivery_silent"]["parse_repeats"] == 0


def test_a_source_whose_identity_cannot_be_taken_is_its_own_outcome():
    """Личность НЕ ВЗЯТА — третий исход ПОВТОРА, а не «не повтор» (инв. #17).

    Ветка ДОСТИЖИМА, и это ЗАМЕР: ``compile`` принимает ``bytearray``, а
    ``bytearray`` НЕХЭШИРУЕМ. Дерево ``ast`` на эту роль НЕ ГОДИТСЯ — деревья
    хэшируются (замер 29.12), и под той причиной ветка была бы НЕДОСТИЖИМА.
    """
    seen = []
    restore, _named, _missing = ticc.install_parse_counter(
        lambda mode, only_ast, src: seen.append(src))
    try:
        compile(bytearray(b"q = 1"), "<probe>", "exec")
        tree = ast.parse("r = 2")
        compile(tree, "<probe>", "exec")
    finally:
        restore()
    #: Три зова: сборка из `bytearray`, сам `ast.parse` (строка) и сборка из
    #: дерева. Личность НЕ ВЗЯТЬ ровно у ПЕРВОГО.
    assert len(seen) == 3, seen
    with pytest.raises(TypeError):
        hash(seen[0])
    #: ОБРАТНАЯ ПОЛОВИНА: у дерева `ast` личность БЕРЁТСЯ, поэтому объявить
    #: причиной «дерево ast» значило бы описать НЕДОСТИЖИМУЮ ветку.
    assert isinstance(hash(seen[2]), int)


# ────────────────────────── СЕДЬМАЯ ОСЬ: РАЗМЕР РАЗБОРА (ADR-1361) ──────────
#
# Шесть осей считают СОБЫТИЯ, а цена живёт в их РАЗМЕРЕ: разбор файла в сто
# строк и в десять тысяч до этой оси были ОДНИМ числом. Долг назван заказом
# владельца G1312 п. 6 (ВТОРОЙ) дословно.


def test_the_unit_door_answers_each_form_of_a_source():
    """ЕДИНИЦА возвращается ВМЕСТЕ с числом, иначе символы сложатся с байтами.

    Голое число было бы величиной без единицы: ``len`` у ``str`` отдаёт
    СИМВОЛЫ, у ``bytes`` — БАЙТЫ, и на кириллице они расходятся ВДВОЕ (тот же
    урок, что у храповика веса ``STATE.md``, где `wc -c` мерил байты при
    пределе, объявленном в символах).
    """
    assert ticc.parse_source_size("абв") == (3, "chars")
    assert ticc.parse_source_size("абв".encode()) == (6, "bytes")
    #: Те же три буквы — ТРИ символа и ШЕСТЬ байт. Это и есть довод против
    #: общей суммы, и он ЗАМЕР, а не рассуждение.
    assert ticc.parse_source_size(bytearray(b"xy")) == (2, "bytes")
    assert ticc.parse_source_size(memoryview(b"xyz")) == (3, "bytes")
    #: ТРЕТИЙ ИСХОД: у готового дерева `ast` размера нет вовсе.
    assert ticc.parse_source_size(
        ast.Module(body=[], type_ignores=[])) == (None, None)
    assert ticc.parse_source_size(None) == (None, None)


def test_the_volume_tally_is_zeroed_by_the_door_that_declares_it():
    """Ключи объёма объявлены ТАМ ЖЕ, где обнуляются, — иначе нарастающий итог.

    Выпади ключ из обнулителя — и объём двери стал бы суммой по ВСЕМ
    предыдущим дверям, то есть ось начала бы отвечать о СОСЕДЯХ (ровно так
    29.12 поползли `names_exhausted`/`names_abandoned`).
    """
    zero = ticc.fresh_tally()
    for key in ("parse_chars", "parse_bytes", "parse_sizeless"):
        assert zero[key] == 0, key


def test_the_payload_volume_is_measured_in_both_units(tmp_path):
    """Порог оси — ОБЪЁМ НАБОРА, и он НЕ РАВЕН числу страниц."""
    a = tmp_path / "a.md"
    a.write_text("абв", encoding="utf-8")
    b = tmp_path / "b.md"
    b.write_text("xy", encoding="utf-8")
    chars, byts, why = ticc.payload_volume([str(a), str(b)])
    assert (chars, byts, why) == (5, 8, ""), (chars, byts, why)
    #: И это ДРУГОЕ число, чем «страниц 2»: порог шести осей тут был бы 2.
    assert chars != 2 and byts != 2


def test_an_unreadable_page_mutes_only_the_unit_it_broke(tmp_path):
    """НЕ ИЗМЕРЕНО по одной единице — не повод гасить ВТОРУЮ (инв. #17).

    `os.stat` на том же файле отвечает ВЕРНО, и объявить неизмеренными обе
    значило бы потерять измеренную.
    """
    good = tmp_path / "good.md"
    good.write_text("ok", encoding="utf-8")
    bad = tmp_path / "bad.md"
    bad.write_bytes(b"\xff\xfe\x00broken")
    chars, byts, why = ticc.payload_volume([str(good), str(bad)])
    assert chars is None, chars
    assert byts == 2 + len(b"\xff\xfe\x00broken"), byts
    assert "СИМВОЛАХ" in why, why


def test_the_volume_axis_names_a_door_the_parse_count_calls_small(tmp_path):
    """ПРЕДМЕТ СЕДЬМОЙ ОСИ: ОДИН разбор, а объём — больше всего набора.

    РАЗЛИЧАЮЩАЯ СЦЕНА. У всех прочих дверей сцены счёт разборов и их объём
    растут ВМЕСТЕ, поэтому мутация «считать события вместо размера» на них
    ВЫЖИЛА БЫ. Здесь ось РАЗБОРА честно говорит «мелочь» (разбор РОВНО один
    при пороге 8), а ось РАЗМЕРА называет дверь предметом — и это ровно та
    цена, о которой шесть осей молчали.
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_parses_one_huge_source"]
    assert row["parses"] == 1, row
    assert row["parses_kind"] == "parse_small", row
    assert row["parse_chars"] == len("HUGE = 1\n") * 6000, row
    assert row["parse_bytes"] == 0, row
    assert row["volume_kind"] == "tree_volume", row


def test_a_volume_that_scales_with_the_payload_is_not_the_subject(tmp_path):
    """ОБРАТНАЯ ПОЛОВИНА: объём ПО НАБОРУ предметом НЕ является.

    Без неё порог «объём больше нуля» объявил бы предметом гейт ADR-886,
    обязанный разобрать КАЖДУЮ уезжающую страницу, то есть краснота пришла бы
    на ВЕРНОМ состоянии (урок ADR-1073).
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_parses_once_per_page"]
    assert row["parse_chars"] > 0, row
    assert row["parse_chars_half"] is not None and \
        row["parse_chars_half"] < row["parse_chars"], row
    assert row["volume_kind"] == "volume_scaled", row


def test_the_two_units_are_carried_by_different_keys(tmp_path):
    """Единица приезжает СВОИМ ключом: байты — не символы."""
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_parses_bytes_not_text"]
    assert row["parse_bytes"] == len(b"BYTES = 1\n") * 6000, row
    assert row["parse_chars"] == 0, row
    assert row["volume_kind"] == "tree_volume", row


def test_mixed_units_are_judged_apart_and_never_summed(tmp_path):
    """СМЕШЕНИЕ единиц судится ПОРОЗНЬ, а не гасит ось и не складывается.

    ⚠️ Первая редакция объявляла смешение исходом НЕ ИЗМЕРЕНО, и замер 29.12
    её ОПРОВЕРГ: у живой двери `enforce_delivery_ref_provenance` постоянная
    часть — **24 757 051 символ** при пороге 6 422 149 И **90 235 байт** по
    набору, то есть отказ прятал бы ЕДИНСТВЕННУЮ находку оси за словом «не
    измерено». Сложения при этом не нужно ни одного: у каждой единицы свой
    порог, и строке достаётся САМЫЙ СТРОГИЙ род.
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_parses_both_units"]
    assert row["parses"] == 2, row
    #: ОБЕ единицы измерены и приехали СВОИМИ числами.
    assert row["parse_chars"] > 0 and row["parse_bytes"] > 0, row
    assert row["volume_kind"] == "tree_volume", row
    #: И причина НАЗЫВАЕТ единицу: читатель, увидевший голое число, не знал бы,
    #: что именно сравнили с порогом.
    assert "символах" in row["volume_why"], row["volume_why"]
    assert row["parses_kind"] != "unmeasured", row


def test_the_units_are_never_added_to_clear_the_threshold():
    """РАЗЛИЧАЮЩАЯ ПРОБА СЛОЖЕНИЯ: порознь мелочь — и СУММОЙ не предмет.

    Шесть символов и шесть байт при пороге десять по КАЖДОЙ единице дают
    «мелочь». Сложи их — выйдет двенадцать, то есть ПРЕДМЕТ, и дверь была бы
    названа по числу, не имеющему единицы вовсе. Без этой пробы мутация
    «сложить единицы» ВЫЖИЛА БЫ: на живом наборе суммы и так за порогом.
    """
    kind, _why = ticc.volume_verdict_for(6, 6, 0, 2, 6, 6, 10, 10,
                                         8, 4, "ok")
    assert kind == "volume_small", kind
    #: ОБРАТНАЯ ПОЛОВИНА: одной единицы ДОСТАТОЧНО, когда она сама за порогом.
    kind2, why2 = ticc.volume_verdict_for(6, 60, 0, 2, 6, 60, 10, 10,
                                          8, 4, "ok")
    assert kind2 == "tree_volume" and "байтах" in why2, (kind2, why2)


def test_parsing_only_empty_sources_is_a_measured_zero_volume():
    """ПУСТОЙ исходник — разбор ЕСТЬ, объём НОЛЬ, и это ЗАМЕР, а не немота.

    Ветка ДОСТИЖИМА: ``compile("", …)`` считается разбором, размер у него
    берётся и равен нулю. Объявить её «на всякий случай» нельзя — такие ветки
    СНИМАЮТ; здесь она отвечает ВЕРНО.
    """
    kind, why = ticc.volume_verdict_for(0, 0, 0, 3, 0, 0, 10, 10,
                                        8, 4, "ok")
    assert (kind, why) == ("no_volume", ""), (kind, why)


def test_a_source_whose_size_cannot_be_taken_is_its_own_outcome(tmp_path):
    """РАЗМЕР НЕ ВЗЯТ — третий исход, а не прибавленный ноль (инв. #17).

    Ветка ДОСТИЖИМА, и это ЗАМЕР: ``compile`` принимает УЖЕ РАЗОБРАННОЕ дерево
    ``ast``, у которого ``len`` нет вовсе. Прибавь такой разбор нулём — и
    объём стал бы НИЖНЕЙ ГРАНИЦЕЙ под видом объёма.
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    row = rows["enforce_delivery_parses_a_ready_tree"]
    assert row["parses"] == 1, row
    assert row["parse_sizeless"] == 1, row
    assert row["parse_chars"] == 0 and row["parse_bytes"] == 0, row
    assert row["volume_kind"] == "unmeasured", row
    assert "РАЗМЕР НЕ ВЗЯТ" in row["volume_why"], row["volume_why"]


def test_a_door_that_parses_nothing_has_a_measured_zero_volume(tmp_path):
    """ЗАМЕР НУЛЯ объёма отличим от «не измерено» своим словом."""
    _got, rows, _root, _pages = _measured(tmp_path)
    silent = rows["enforce_delivery_silent"]
    assert silent["volume_kind"] == "no_volume", silent
    assert silent["volume_why"] == "", silent


def test_the_volume_axis_is_unmeasured_when_nobody_asked_it():
    """«Объём ноль» без стока есть молчание под видом замера."""
    kind, why = ticc.volume_verdict_for(0, 0, 0, 0, None, None, 10, 10,
                                        8, 4, "ok", (), (), asked=False)
    assert kind == "unmeasured" and "НЕ СПРОШЕНА" in why, (kind, why)


def test_a_missing_parse_door_mutes_the_volume_axis_too():
    """Пропажа двери счёта гасит и объём: он был бы нижней границей."""
    kind, why = ticc.volume_verdict_for(99, 0, 0, 3, 0, 0, 10, 10,
                                        8, 4, "ok", ("builtins.compile",), ())
    assert kind == "unmeasured" and "НИЖНЕЙ ГРАНИЦЕЙ" in why, (kind, why)


def test_a_foreign_parse_door_mutes_the_volume_axis_too():
    """ЧУЖАЯ дверь разбора: разобранного ею объёма мера не видит."""
    kind, why = ticc.volume_verdict_for(99, 0, 0, 3, 0, 0, 10, 10,
                                        8, 4, "ok", (), ("exec",))
    assert kind == "unmeasured" and "ЧУЖАЯ" in why, (kind, why)


def test_the_volume_axis_is_unmeasured_without_the_differential():
    """По ОДНОЙ точке «объём от набора не зависит» и «растёт» НЕРАЗЛИЧИМЫ."""
    kind, why = ticc.volume_verdict_for(99, 0, 0, 3, None, None, 10, 10,
                                        8, None, "ok")
    assert kind == "unmeasured" and "дифференциал" in why, (kind, why)


def test_an_unmeasured_payload_volume_is_not_a_zero_threshold():
    """Порога НЕТ ⇒ НЕ ИЗМЕРЕНО. Нулевой порог объявил бы предметом всё.

    Это обратная сторона предыдущей пробы: подставь мера ноль вместо
    «не измерено» — и ЛЮБАЯ дверь с одним разбором стала бы предметом, то есть
    ошибка пошла бы в сторону выдуманной находки.
    """
    kind, why = ticc.volume_verdict_for(99, 0, 0, 3, 99, 0, None, None,
                                        8, 4, "ok")
    assert kind == "unmeasured" and "ОБЪЁМ НАБОРА" in why, (kind, why)
    #: ОБРАТНАЯ ПОЛОВИНА: порог ЕСТЬ ⇒ род считается, а не гаснет.
    kind2, _why2 = ticc.volume_verdict_for(99, 0, 0, 3, 99, 0, 10, 10,
                                           8, 4, "ok")
    assert kind2 == "tree_volume", kind2


def test_the_volume_threshold_is_the_volume_and_not_the_page_count():
    """ПОРОГ СВОЙ: сравнивать объём со СТРАНИЦАМИ значило бы равнять единицы.

    Одна и та же постоянная часть объёма (100 символов) при пороге-объёме 10
    есть ПРЕДМЕТ, а при пороге-объёме 1000 — мелочь. Возьми ось порог шести
    соседей (страниц 8), и вердикт был бы один и тот же в обоих случаях.
    """
    big, _ = ticc.volume_verdict_for(100, 0, 0, 1, 100, 0, 10, 10,
                                     8, 4, "ok")
    small, _ = ticc.volume_verdict_for(100, 0, 0, 1, 100, 0, 1000, 1000,
                                       8, 4, "ok")
    assert (big, small) == ("tree_volume", "volume_small"), (big, small)


def test_a_volume_subject_alone_yields_one_not_zero():
    """Код возврата спрашивает и СЕДЬМУЮ ось: иначе предмет вернул бы 0."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_spawn", "records_kind":
                        "no_child_enum", "parses_kind": "parse_small",
                        "volume_kind": "tree_volume"}]}
    assert ticc.exit_code_for(report) == ticc.FOUND_EXIT


def test_an_unmeasured_volume_alone_yields_two_not_zero():
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_spawn", "records_kind":
                        "no_child_enum", "parses_kind": "no_parse",
                        "volume_kind": "unmeasured"}]}
    assert ticc.exit_code_for(report) == ticc.UNMEASURED_EXIT


def test_a_clean_seventh_axis_still_yields_zero():
    """ОБРАТНАЯ половина кода возврата: чисто по СЕМИ осям — по-прежнему ноль."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "payload_only",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_spawn", "records_kind":
                        "no_child_enum", "parses_kind": "parse_scaled",
                        "volume_kind": "volume_scaled"}]}
    assert ticc.exit_code_for(report) == ticc.CLEAN_EXIT


def test_the_child_measurement_carries_the_volume_axis_too(tmp_path):
    """Объём ДОЕХАЛ из дочернего замера НЕПУСТЫМ и ОБЕИМИ единицами.

    Не поедет — у седьмой оси останется ОДНА точка, и род КАЖДОЙ двери станет
    `unmeasured` по вине самой меры.
    """
    root, pages = _fake_tree(tmp_path)
    counts, why = ticc._child_tree_counts(root, "fake_delivery.py",
                                          ticc.half_payload(pages))
    assert counts is not None, why
    huge = counts["enforce_delivery_parses_one_huge_source"]
    assert huge["parse_chars"] == len("HUGE = 1\n") * 6000, huge
    assert huge["parse_bytes"] == 0, huge
    byts = counts["enforce_delivery_parses_bytes_not_text"]
    assert byts["parse_bytes"] == len(b"BYTES = 1\n") * 6000, byts


def test_the_volume_threshold_is_not_paid_on_the_read_axis():
    """ДВЕРЬ, СУДЯЩАЯ ОСЬ, НЕ ВПРАВЕ НА НЕЙ ПЛАТИТЬ — и это меряется AST.

    ``payload_volume`` читает КАЖДУЮ страницу набора, чтобы сосчитать символы.
    Позови её прибор внутри окна счёта (`measure`), и эти чтения легли бы на
    ось ЧТЕНИЯ как чтение НАБОРА — прибор двигал бы собственное число. Вопрос
    «зовётся ли она ВНУТРИ окна» разрешим по AST, а вопрос «встречается ли имя
    в теле» — нет, поэтому меряется ИМЕННО зов.
    """
    tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
    callers = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for inner in ast.walk(node):
            if isinstance(inner, ast.Call) and \
                    isinstance(inner.func, ast.Name) and \
                    inner.func.id == "payload_volume":
                callers.add(node.name)
    #: Зовущий РОВНО один, и это НЕ `measure`: счётчики там уже сняты.
    assert callers == {"apply_differential"}, callers


def test_the_report_prints_both_units_and_the_whence_of_the_threshold(tmp_path):
    """ВЫБОР ПЕЧАТАЕТСЯ, и ОБЕ единицы названы: одно число без единицы немо.

    Читатель, увидевший «порог 6422149», не знал бы, символы это или байты, —
    а они расходятся вдвое. И он не знал бы, назван порог ВХОДОМ или взят
    умолчанием, то есть не смог бы перемерить вердикт.
    """
    root, _pages = _fake_tree(tmp_path)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md"])
    assert "порог оси РАЗМЕРА" in got.stdout, got.stdout[:400]
    line = [ln for ln in got.stdout.splitlines()
            if ln.startswith("порог оси РАЗМЕРА")][0]
    assert "символов" in line and "байтов" in line, line
    assert "умолчание = ОБЪЁМ НАБОРА" in line, line
    #: ⚠️ ДЫРА СЦЕНЫ, найденная мутацией M20 (#1548): строку «размер НЕ ВЗЯТ» не
    #: проверял НИКТО, и подмена счёта литеральным нулём ВЫЖИЛА. Третий исход,
    #: не доехавший до читателя, неотличим от нуля — ровно тот дефект, против
    #: которого он заведён (инв. #17).
    sizeless = [ln for ln in got.stdout.splitlines()
                if "размер НЕ ВЗЯТ" in ln and "размер НЕ ВЗЯТ 0" not in ln]
    assert sizeless, [ln for ln in got.stdout.splitlines()
                      if "объём разбора" in ln]
    assert "размер НЕ ВЗЯТ 1" in sizeless[0], sizeless[0]
    #: ОБРАТНАЯ ПОЛОВИНА: назван входом ⇒ печатается ВХОД, а не умолчание.
    given = _cli(["--repo-root", str(root), "--delivery-module",
                  "fake_delivery.py", "--payload", "pages/*.md",
                  "--volume-min", "77"])
    gline = [ln for ln in given.stdout.splitlines()
             if ln.startswith("порог оси РАЗМЕРА")][0]
    assert "[ВХОД]" in gline and "символов 77" in gline, gline


def test_the_volume_min_is_an_input_that_changes_the_verdict(tmp_path):
    """Порог оси — ВХОД: с поднятым порогом дверь уходит из ПРЕДМЕТА РАЗМЕРА.

    Без входа ни одна проба не могла бы СНЯТЬ предмет седьмой оси, чтобы
    утверждать о соседней, — её вердикт стал бы ответом о чужой оси (дословно
    довод ADR-1343, добавившего второй порог в сцену `--tree-min`).
    """
    root, _pages = _fake_tree(tmp_path)
    low = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md", "--json"])
    rows = {r["door"]: r for r in json.loads(low.stdout)["rows"]}
    assert rows["enforce_delivery_parses_one_huge_source"]["volume_kind"] == \
        "tree_volume", rows["enforce_delivery_parses_one_huge_source"]
    high = _cli(["--repo-root", str(root), "--delivery-module",
                 "fake_delivery.py", "--payload", "pages/*.md", "--json",
                 "--volume-min", "99999999"])
    rows2 = {r["door"]: r for r in json.loads(high.stdout)["rows"]}
    assert rows2["enforce_delivery_parses_one_huge_source"]["volume_kind"] == \
        "volume_small", rows2["enforce_delivery_parses_one_huge_source"]



def test_a_subject_in_one_unit_outranks_unmeasured_in_the_other():
    """РАЗЛИЧАЮЩАЯ СЦЕНА ПОРЯДКА РОДОВ: НАХОДКА строже НЕИЗМЕРЕННОГО.

    ⚠️ **ДЫРА СЦЕНЫ, найденная мутацией M12 (#1548).** Ни одна сцена не подавала
    двери, у которой ОДНА единица даёт предмет, а у ВТОРОЙ порога НЕТ: у двери
    смешанных единиц обе были ИЗМЕРЕНЫ, поэтому перестановка порядка родов
    («НЕ ИЗМЕРЕНО поверх находки») не меняла НИЧЕГО и мутация ВЫЖИЛА.

    Порядок тот же, что у кода возврата прибора: «находки И неизмеренное вместе
    дают 1 и СКАЗАННУЮ нижнюю границу». Выдай здесь `unmeasured` — и
    единственная находка оси утонула бы в слове «не измерено», то есть
    вернулась бы ровно та цена, которую замер 29.12 назвал у первой редакции.
    """
    kind, why = ticc.volume_verdict_for(100, 50, 0, 2, 100, 50, 10, None,
                                        8, 4, "ok")
    assert kind == "tree_volume", (kind, why)
    #: Неизмеренная ВТОРАЯ единица при этом НАЗВАНА, а не проглочена.
    assert "ОБЪЁМ НАБОРА в байтах НЕ ИЗМЕРЕН" in why, why
    #: ОБРАТНАЯ ПОЛОВИНА: без находки верх берёт НЕ ИЗМЕРЕНО, а не «мелочь».
    kind2, why2 = ticc.volume_verdict_for(6, 50, 0, 2, 6, 50, 10, None,
                                          8, 4, "ok")
    assert kind2 == "unmeasured", (kind2, why2)


# ─────────── ВОСЬМАЯ ось (ADR-1362): РАЗМЕР ЧТЕНИЯ ───────────
# Долг назван заказом владельца (G1313 п. 3, ВТОРОЙ) и — ещё раньше — САМОЙ
# седьмой осью: «у ЧТЕНИЯ размер живёт в ПРОЧИТАННЫХ байтах, и дверь `open`
# его в момент открытия НЕ ЗНАЕТ». Поэтому у этой оси дверь счёта ВТОРАЯ —
# обёртка над ВОЗВРАЩЁННЫМ объектом, — и вопрос о её единственности задаётся
# отдельно, ВО ВРЕМЯ ЗОВА, а не по AST модуля доставки.


def test_the_read_size_door_answers_each_form_of_a_return():
    """ЗАМЕР форм возврата: на нём стои́т вся единица оси.

    Форм ТРИ, и третья не схлопывается во вторую. Сведи их — и `readlines`
    докладывал бы ЧИСЛО СТРОК под видом объёма (то есть ось повторила бы
    ровно тот дефект, который закрывает), а `readinto` падал бы на `len(int)`.
    """
    assert ticc.read_chunk_size("read", "щщщ") == (3, "chars")
    assert ticc.read_chunk_size("read", b"BBBB") == (4, "bytes")
    assert ticc.read_chunk_size("read", bytearray(b"BB")) == (2, "bytes")
    assert ticc.read_chunk_size("read", memoryview(b"BBB")) == (3, "bytes")
    #: СПИСОК кусков: СУММА размеров, а НЕ длина списка (её было бы 2).
    assert ticc.read_chunk_size("readlines", ["щщ", "щщщ"]) == (5, "chars")
    #: ЧИСЛО у `readinto` есть САМ размер, и спрашивается оно по ИМЕНИ: по
    #: типу «целое ⇒ размер» размером стало бы любое целое любой двери.
    assert ticc.read_chunk_size("readinto", 64) == (64, "bytes")
    assert ticc.read_chunk_size("readinto1", 7) == (7, "bytes")
    #: ТРЕТИЙ ИСХОД: `RawIOBase.read` на неблокирующем потоке отдаёт `None` —
    #: «ничего не прочитано СЕЙЧАС», а не «прочитано ноль байт».
    assert ticc.read_chunk_size("read", None) == (None, None)
    #: То же число, пришедшее от ЧИТАЮЩЕЙ двери, размером НЕ является.
    assert ticc.read_chunk_size("read", 64) == (None, None)


def test_a_mixed_list_of_chunks_is_unmeasured_not_summed():
    """Символы с байтами не складываются и в СПИСКЕ тоже."""
    assert ticc.read_chunk_size("readlines", ["щщ", b"BB"]) == (None, None)


def test_an_empty_readlines_is_a_measured_zero_not_a_sizeless_read():
    """Пустой список — ИЗМЕРЕНО И РАВНО НУЛЮ, единицы у нуля нет.

    Объяви его «размер НЕ ВЗЯТ» — и ось гасла бы на чтении пустого файла,
    то есть НЕ ИЗМЕРЕНО выдавалось бы за находку о двери (инв. #17).
    """
    size, unit = ticc.read_chunk_size("readlines", [])
    assert (size, unit) == (0, None)


def test_the_read_volume_tally_is_zeroed_by_the_door_that_declares_it():
    """Ключи ВОСЬМОЙ оси объявлены ТАМ ЖЕ, где обнуляются.

    Выпади ключ из одной копии — счёт двери стал бы НАРАСТАЮЩИМ ИТОГОМ по
    соседям, и ось начала бы отвечать о ЧУЖОЙ двери (так 29.12 поползли
    `names_exhausted`/`names_abandoned`).
    """
    keys = ticc.fresh_tally()
    for want in ("read_chars", "read_bytes", "read_sizeless", "read_peeked",
                 "read_unwrapped", "read_escapes", "read_doors"):
        assert want in keys, want


def test_a_fat_file_read_once_is_told_apart_from_a_byte_read_once(tmp_path):
    """ПРЕДМЕТ ОСИ: у обеих дверей «чтений 1», а цена разная В СОТНИ РАЗ.

    До восьмой оси прибор этих двух дверей не различал НИЧЕМ — ровно тот
    дефект, который ось ИМЁН сняла у оси ОБХОДА, а ось РАЗМЕРА — у РАЗБОРА.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    rows = _rows(got)
    fat = rows["enforce_delivery_reads_a_fat_file_outside_the_payload"]
    thin = rows["enforce_delivery_two_fixed_files"]
    #: ОСЬ ЧТЕНИЯ их почти не различает…
    assert fat["tree"] == 1 and thin["tree"] == 2, (fat["tree"], thin["tree"])
    #: …а ОСЬ РАЗМЕРА ЧТЕНИЯ различает.
    assert fat["read_chars"] == 4000, fat
    assert thin["read_chars"] == len("NAME") * 2, thin


def test_the_two_read_units_are_carried_by_different_keys(tmp_path):
    """Кириллица: 4000 СИМВОЛОВ и 8000 байт — одна сумма была бы без единицы."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    chars = rows["enforce_delivery_reads_a_fat_file_outside_the_payload"]
    byts = rows["enforce_delivery_reads_bytes_outside_the_payload"]
    assert (chars["read_chars"], chars["read_bytes"]) == (4000, 0), chars
    assert (byts["read_chars"], byts["read_bytes"]) == (0, 4000), byts


def test_readlines_counts_the_volume_and_not_the_number_of_lines(tmp_path):
    """`len` у списка есть ЧИСЛО СТРОК — то есть снова СЧЁТ СОБЫТИЙ."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    got = rows["enforce_delivery_reads_the_lines_at_once"]
    #: 100 строк по «щщщ\n» — объём 400 СИМВОЛОВ, а не 100.
    assert got["read_chars"] == 400, got
    assert got["read_doors"] == {"readlines": 1}, got


def test_iterating_the_lines_is_counted_by_the_protocol_door(tmp_path):
    """`__next__` отдать через `__getattr__` НЕЛЬЗЯ: его ищут у ТИПА.

    Сними метод с класса обёртки — и `for line in fh` перестал бы считаться
    вовсе, то есть дверь вышла бы «не прочла ни байта» при полном проходе
    файла. Замер 29.12 отдельно показал, что через обёртку `__next__` НЕ
    задевает `readline`, то есть двойного счёта у пары нет.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    got = rows["enforce_delivery_iterates_the_lines"]
    assert got["read_chars"] == 400, got
    assert got["read_doors"] == {"__next__": 100}, got


def test_readinto_reports_its_return_and_not_its_length(tmp_path):
    """У `readinto` размер есть САМ ВОЗВРАТ: `len(int)` не определён вовсе."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    got = rows["enforce_delivery_reads_into_a_buffer"]
    assert got["read_bytes"] == 64, got
    assert got["read_sizeless"] == 0, got


def test_peeking_is_named_apart_and_never_folded_into_the_volume(tmp_path):
    """ЗАМЕР 29.12: `peek` НЕ ПОТРЕБЛЯЕТ — следующий `read` отдаёт ТЕ ЖЕ байты.

    Сложи подсмотренное с прочитанным — объём стал бы ВЕРХНЕЙ ГРАНИЦЕЙ под
    видом объёма. Промолчи о нём — дверь, читающая ТОЛЬКО `peek`, вышла бы
    «не прочла ни байта», то есть замером нуля неизмеренного (инв. #17).
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    got = rows["enforce_delivery_only_peeks"]
    assert got["read_peeked"] > 0, got
    assert (got["read_chars"], got["read_bytes"]) == (0, 0), got
    #: Род при этом ЗАМЕР НУЛЯ, а подсмотренное НАЗВАНО рядом.
    kind, why = ticc.read_volume_verdict_for(0, 0, 0, 1, 0, (), 0, 0,
                                             10, 10, 8, 4, "ok",
                                             peeked=4000)
    assert kind == "no_read_volume" and "подсмотрено" in why, (kind, why)


def test_an_escape_hatch_mutes_the_axis_and_names_itself(tmp_path):
    """ЕДИНСТВЕННОСТЬ ВТОРОЙ ДВЕРИ — вопрос ВО ВРЕМЯ ЗОВА, а не по AST.

    `.buffer` отдаёт ПОДЛИННЫЙ объект, и чтение через него не задевает ни
    одного посчитанного метода. Спроси о лазейке разбор модуля доставки — и
    лазейка ЗА ХОПОМ у помощника осталась бы невидимой (та же граница, о
    которую спотыкались сторож претензии `injected-clock` и перепись
    ADR-1073).
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    got = rows["enforce_delivery_reads_through_the_escape_hatch"]
    assert got["read_escapes"] == ["buffer"], got
    kind, why = ticc.read_volume_verdict_for(0, 0, 0, 1, 0, ("buffer",),
                                             0, 0, 10, 10, 8, 4, "ok")
    assert kind == "unmeasured" and "buffer" in why, (kind, why)
    #: ОБРАТНАЯ ПОЛОВИНА: лазейки нет ⇒ ось МОЛЧИТ и считает.
    kind2, _why2 = ticc.read_volume_verdict_for(99, 0, 0, 1, 0, (), 99, 0,
                                                10, 10, 8, 4, "ok")
    assert kind2 == "tree_read_volume", kind2


def test_an_escape_is_asked_before_the_measured_zero():
    """ПОРЯДОК: лазейка ВЫШЕ замера нуля, и это не косметика.

    Дверь, достававшая подлинник через `.buffer`, могла не позвать НИ ОДНОГО
    посчитанного метода — тогда «не открыла ни файла» было бы ЗАМЕРОМ НУЛЯ
    НЕИЗМЕРЕННОГО, то есть ровно тем обменом, против которого написан класс.
    """
    kind, _why = ticc.read_volume_verdict_for(0, 0, 0, 0, 0, ("raw",),
                                              None, None, 10, 10, 8, 4, "ok")
    assert kind == "unmeasured", kind


def test_a_write_handle_is_wrapped_and_reads_a_measured_zero(tmp_path):
    """У открытого НА ЗАПИСЬ ноль получается САМ, а не отдельной веткой.

    ⚠️ Это ПОПРАВКА, снятая замером, а не вкусом. Первая редакция двери
    отделяла писателя особой веткой, чтобы назвать его замером нуля. Замер
    29.12 её опроверг: `open(path, "w")` отдаёт `TextIOWrapper`, у которого
    `read` ЕСТЬ — он поднимает `UnsupportedOperation` при ЗОВЕ, а не
    отсутствует. Значит писатель и так уходит в ветку обёртки, а особая
    вторая была гейтом, которого не убила бы ни одна мутация.

    Утверждается РОВНО измеренное: атрибут есть, обёртка стои́т, посчитанных
    методов никто не звал, и объём поэтому ноль — при `unwrapped` = 0.
    """
    probe = tmp_path / "w.txt"
    with open(probe, "w", encoding="utf-8") as fh:
        assert hasattr(fh, "read"), "писатель БЕЗ `read` — тогда ветка нужна"
    with open(probe, "wb") as fb:
        assert hasattr(fb, "read"), "двоичный писатель БЕЗ `read`"
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    got = rows["enforce_delivery_writes_outside_the_payload"]
    assert got["read_unwrapped"] == 0, got
    assert (got["read_chars"], got["read_bytes"]) == (0, 0), got


def test_a_form_with_no_declared_door_at_all_is_its_own_outcome():
    """Форма, у которой нет НИ чтения, НИ записи, — ТРЕТИЙ ИСХОД.

    Вернуть её нетронутой и промолчать значило бы объявить замером нуля цену,
    которой прибор не мерил (дословно дефект, закрытый ADR-1338 у оси обхода).
    """
    seen = []

    class _Opaque:
        pass

    got = ticc.observe_read_stream(_Opaque(), lambda d, **k: seen.append(k))
    assert isinstance(got, _Opaque), got
    assert seen == [{"unwrapped": 1}], seen
    kind, why = ticc.read_volume_verdict_for(0, 0, 0, 1, 1, (), 0, 0,
                                             10, 10, 8, 4, "ok")
    assert kind == "unmeasured" and "НЕ РАСКРЫТА" in why, (kind, why)


def test_the_wrapper_hands_the_whole_stream_back_to_the_door(tmp_path):
    """Обёртка НИЧЕГО не потребляет сама — иначе дверь получила бы огрызок.

    Это то же свойство, что у `_CountedEnumeration` оси имён: мера считает
    ПРОХОДЯЩЕЕ, а не забирает его себе.
    """
    page = tmp_path / "p.txt"
    page.write_text("щщщ\nщщ\n", encoding="utf-8")
    seen = []
    with ticc.observe_read_stream(open(page, encoding="utf-8"),
                                  lambda d, **k: seen.append((d, k))) as fh:
        assert fh.read() == "щщщ\nщщ\n"
    assert seen and seen[0][0] == "read", seen


def test_a_descriptor_is_not_wrapped_by_the_reader(tmp_path):
    """Канал порождённого процесса обёрткой НЕ накрывается (ADR-1344).

    За дескриптором файла дерева нет ни одного, а `subprocess` зовёт
    `io.open` именно так: обернув канал, прибор полез бы в поток ЧУЖОГО
    процесса, то есть менял бы поведение измеряемого.
    """
    tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
    guarded = False
    for node in ast.walk(tree):
        if (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == "counting_open"):
            body = ast.dump(node)
            guarded = ('descriptor' in body
                       and 'observe_read_stream' in body)
    assert guarded, "обёртка чтения обязана стоять ЗА вопросом о дескрипторе"


def test_the_read_volume_axis_is_unmeasured_when_nobody_asked_it():
    """«Прочитано ноль» без стока есть молчание под видом замера."""
    kind, why = ticc.read_volume_verdict_for(0, 0, 0, 0, 0, (), None, None,
                                             10, 10, 8, 4, "ok", asked=False)
    assert kind == "unmeasured" and "НЕ СПРОШЕНА" in why, (kind, why)


def test_the_read_volume_axis_is_unmeasured_without_the_differential():
    """По ОДНОЙ точке «объём от набора не зависит» и «растёт» НЕРАЗЛИЧИМЫ."""
    kind, why = ticc.read_volume_verdict_for(99, 0, 0, 1, 0, (), None, None,
                                             10, 10, 8, None, "ok")
    assert kind == "unmeasured" and "дифференциал" in why, (kind, why)


def test_a_size_that_cannot_be_taken_mutes_the_read_volume_axis():
    """РАЗМЕР НЕ ВЗЯТ — третий исход, а не ноль (инв. #17)."""
    kind, why = ticc.read_volume_verdict_for(99, 0, 1, 1, 0, (), 99, 0,
                                             10, 10, 8, 4, "ok")
    assert kind == "unmeasured" and "РАЗМЕР НЕ ВЗЯТ" in why, (kind, why)


def test_a_door_that_reads_nothing_has_a_measured_zero_read_volume():
    """ЗАМЕР НУЛЯ здесь ШТАТЕН: слепок ADR-774 отдаёт байты из ПАМЯТИ."""
    kind, why = ticc.read_volume_verdict_for(0, 0, 0, 0, 0, (), 0, 0,
                                             10, 10, 8, 4, "ok")
    assert (kind, why) == ("no_read_volume", ""), (kind, why)


def test_an_unmeasured_payload_volume_is_not_a_zero_read_threshold():
    """Порога НЕТ ⇒ НЕ ИЗМЕРЕНО. Нулевой порог объявил бы предметом ВСЁ."""
    kind, why = ticc.read_volume_verdict_for(99, 0, 0, 1, 0, (), 99, 0,
                                             None, None, 8, 4, "ok")
    assert kind == "unmeasured" and "ОБЪЁМ НАБОРА" in why, (kind, why)
    kind2, _why2 = ticc.read_volume_verdict_for(99, 0, 0, 1, 0, (), 99, 0,
                                                10, 10, 8, 4, "ok")
    assert kind2 == "tree_read_volume", kind2


def test_a_read_that_scales_with_the_payload_is_not_the_subject():
    """ОБРАТНАЯ ПОЛОВИНА: цену объясняет доставка ⇒ предмета НЕТ."""
    #: 8 страниц → 800 символов, 4 страницы → 400: постоянная часть НОЛЬ.
    kind, _why = ticc.read_volume_verdict_for(800, 0, 0, 8, 0, (), 400, 0,
                                              10, 10, 8, 4, "ok")
    assert kind == "read_volume_scaled", kind


def test_the_read_units_are_never_added_to_clear_the_threshold():
    """Сложения НЕТ НИ ОДНОГО: 6 + 6 при пороге 10 предметом не становятся.

    Постоянная часть у ОБЕИХ единиц равна 6 (на половине набора прочитано
    столько же), то есть каждая порога не достигла. Сложи их — вышло бы 12
    при пороге 10, и дверь стала бы предметом по числу, не имеющему единицы.
    """
    kind, _why = ticc.read_volume_verdict_for(6, 6, 0, 2, 0, (), 6, 6,
                                              10, 10, 8, 4, "ok")
    assert kind == "read_volume_small", kind


def test_a_subject_in_one_read_unit_outranks_unmeasured_in_the_other():
    """НАХОДКА строже неизмеренного — И НЕ ПРОГЛАТЫВАЕТ ЕГО (инв. #17).

    Это дословно находка мутационного прогона #1548 у седьмой оси: причины
    неизмеренных единиц обязаны ехать РЯДОМ с причиной вердикта, иначе
    нижняя граница выдаётся за полный ответ.
    """
    kind, why = ticc.read_volume_verdict_for(99, 5, 0, 2, 0, (), 99, None,
                                             10, 10, 8, 4, "ok")
    assert kind == "tree_read_volume", (kind, why)
    assert "постоянная часть" in why and "дифференциал" in why, why


def test_the_read_volume_threshold_is_its_own_input_not_the_volume_one():
    """ВХОД СВОЙ: объём РАЗБОРА и объём ЧТЕНИЯ — РАЗНЫЕ утверждения.

    Общий рычаг не дал бы ни одной пробе снять предмет ОДНОЙ оси, чтобы
    утверждать о другой, — дословно довод, которым входы заведены у трёх
    соседних осей.
    """
    src = _SCRIPT.read_text(encoding="utf-8")
    assert "--read-volume-min" in src
    tree = ast.parse(src)
    names = {n.value for n in ast.walk(tree)
             if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert "read_volume_chars" in names and "read_volume_bytes" in names


def test_a_read_volume_subject_alone_yields_one_not_zero():
    """Код возврата спрашивает и ВОСЬМУЮ ось: иначе предмет вернул бы 0."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_spawn",
                        "records_kind": "no_child_enum",
                        "parses_kind": "no_parse", "volume_kind": "no_volume",
                        "read_volume_kind": "tree_read_volume"}]}
    assert ticc.exit_code_for(report) == ticc.FOUND_EXIT


def test_an_unmeasured_read_volume_alone_yields_two_not_zero():
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_spawn",
                        "records_kind": "no_child_enum",
                        "parses_kind": "no_parse", "volume_kind": "no_volume",
                        "read_volume_kind": "unmeasured"}]}
    assert ticc.exit_code_for(report) == ticc.UNMEASURED_EXIT


def test_a_clean_eighth_axis_still_yields_zero():
    """ОБРАТНАЯ половина кода возврата: чисто по ВОСЬМИ осям — по-прежнему 0."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "payload_only",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_spawn",
                        "records_kind": "no_child_enum",
                        "parses_kind": "parse_scaled",
                        "volume_kind": "volume_scaled",
                        "read_volume_kind": "read_volume_scaled"}]}
    assert ticc.exit_code_for(report) == ticc.CLEAN_EXIT


def test_the_child_measurement_carries_the_read_volume_axis_too(tmp_path):
    """Прочитанный объём ДОЕХАЛ из дочернего замера ОБЕИМИ единицами.

    Не поедет — у восьмой оси останется ОДНА точка, и род КАЖДОЙ двери станет
    `unmeasured` по вине самой меры.
    """
    root, pages = _fake_tree(tmp_path)
    counts, why = ticc._child_tree_counts(root, "fake_delivery.py",
                                          ticc.half_payload(pages))
    assert counts is not None, why
    fat = counts["enforce_delivery_reads_a_fat_file_outside_the_payload"]
    assert fat["read_chars"] == 4000, fat
    assert fat["read_bytes"] == 0, fat
    byts = counts["enforce_delivery_reads_bytes_outside_the_payload"]
    assert byts["read_bytes"] == 4000, byts


def test_the_report_prints_both_read_units_and_the_whence(tmp_path):
    """ОБЕ единицы, подсмотренное, невзятый размер и ЛАЗЕЙКИ — пятью числами.

    Сведи их — и «прочла поток целиком» стало бы неотличимо от «заглянула в
    него», а «мера этого пути НЕ ВИДИТ» — от «прочитано ноль».
    """
    root, _pages = _fake_tree(tmp_path, pages=8, vocab=16)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md"])
    assert "порог оси РАЗМЕРА ЧТЕНИЯ" in got.stdout
    assert "умолчание" in got.stdout
    assert "объём ЧТЕНИЯ: символов" in got.stdout
    assert "подсмотрено" in got.stdout
    assert "ЛАЗЕЕК" in got.stdout
    assert "итог по родам РАЗМЕРА ЧТЕНИЯ" in got.stdout
    assert "по оси РАЗМЕРА ЧТЕНИЯ" in got.stdout


def test_the_read_volume_min_is_an_input_that_changes_the_verdict(tmp_path):
    """Порог НАЗВАН входом ⇒ та же дверь уходит из предмета ВОСЬМОЙ оси."""
    root, _pages = _fake_tree(tmp_path, pages=8, vocab=16)
    got = _cli(["--repo-root", str(root), "--delivery-module",
                "fake_delivery.py", "--payload", "pages/*.md",
                "--read-volume-min", "99999999"])
    assert "порог оси РАЗМЕРА ЧТЕНИЯ (своя единица, НЕ страницы) [ВХОД]" \
        in got.stdout
    assert "ЧИТАЕТ ОБЪЁМ ДЕРЕВА" not in got.stdout
    #: ОБРАТНАЯ ПОЛОВИНА: без входа предмет восьмой оси НАЗВАН.
    bare = _cli(["--repo-root", str(root), "--delivery-module",
                 "fake_delivery.py", "--payload", "pages/*.md"])
    assert "ЧИТАЕТ ОБЪЁМ ДЕРЕВА" in bare.stdout


def test_the_read_volume_threshold_is_not_paid_on_the_axis_it_measures():
    """ДВЕРЬ, СУДЯЩАЯ ОСЬ, НЕ ВПРАВЕ НА НЕЙ ПЛАТИТЬ — меряется AST.

    Порог восьмой оси берётся у ТОЙ ЖЕ `payload_volume`, что и порог седьмой,
    и читает она КАЖДУЮ страницу набора. Позови её прибор внутри окна счёта —
    эти чтения легли бы на ось ЧТЕНИЯ И на её собственный объём, то есть
    прибор двигал бы два своих числа разом.
    """
    tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
    callers = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for inner in ast.walk(node):
            if (isinstance(inner, ast.Call)
                    and isinstance(inner.func, ast.Name)
                    and inner.func.id == "payload_volume"):
                callers.add(node.name)
    assert callers == {"apply_differential"}, callers


# ---------------------------------------------------------------------------
# ДЕВЯТАЯ ось (ADR-1363) — РАЗМЕР ИМЕНИ.
# ---------------------------------------------------------------------------


def test_the_handed_name_size_answers_by_form_not_by_duck_typing():
    """ЕДИНСТВЕННАЯ дверь размера имени: форма спрашивается ПО ТИПУ.

    Замер 30.12 (python 3.13.11) назвал ТРИ формы, и каждая проверяется здесь
    своим утверждением, а не одним «что-нибудь вернулось».
    """
    assert ticc.handed_name_size("щщщ") == (3, "chars", "str")
    assert ticc.handed_name_size(b"BBBB") == (4, "bytes", "bytes")
    assert ticc.handed_name_size(bytearray(b"BB")) == (2, "bytes", "bytes")


def test_a_direntry_is_measured_by_its_cached_name(tmp_path):
    """`os.DirEntry` → размер его `.name`, и обращения к диску НЕТ ни одного."""
    (tmp_path / ("x" * 40)).mkdir()
    with os.scandir(tmp_path) as it:
        entry = next(iter(it))
        assert ticc.handed_name_size(entry) == (40, "chars", "direntry")


def test_a_path_is_not_credited_with_the_length_of_its_tail():
    """⚠️ ПРЕДМЕТ отвергнутой утиной проверки.

    `pathlib.Path` тоже несёт `.name`, но означает он ХВОСТ полного пути.
    Зачти дверь его утиной проверкой — и полному пути в сотню символов
    досталась бы длина хвоста, то есть мера ошибалась бы в сторону «ДЁШЕВО»,
    ровно как ошибается счёт событий. Форма, которой мера не знает, есть
    ТРЕТИЙ ИСХОД (инв. #17), а не ноль символов.
    """
    long_path = Path("/a/very/long/directory/chain/that/costs/characters/t.md")
    size, unit, form = ticc.handed_name_size(long_path)
    assert (size, unit) == (None, None), (size, unit)
    assert form == "PosixPath", form
    #: Обратная половина: хвост этого же пути дверь мерит ВЕРНО — отказ выше
    #: про ФОРМУ, а не про неумение считать.
    assert ticc.handed_name_size(long_path.name) == (4, "chars", "str")


def test_the_name_volume_tally_is_zeroed_by_the_door_that_declares_it():
    """Ключи ДЕВЯТОЙ оси объявлены ТАМ ЖЕ, где обнуляются."""
    keys = ticc.fresh_tally()
    for want in ("name_chars", "name_bytes", "name_sizeless",
                 "name_size_forms"):
        assert want in keys, want


def test_thirty_long_names_are_told_apart_from_thirty_short_ones(tmp_path):
    """ПРЕДМЕТ ОСИ: у обеих дверей счёт имён РАВЕН, а цена разная в полсотни раз.

    Равенство счёта здесь НЕСУЩЕЕ. Разойдись каталоги ещё и числом имён — и
    мутация «считать штуки вместо символов» ВЫЖИЛА БЫ: оба числа изменились бы
    заодно, и проба не различила бы, на какое из них смотрит прибор.
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    long_row = rows["enforce_delivery_gets_long_names"]
    short_row = rows["enforce_delivery_gets_short_names"]
    #: ОСЬ ИМЁН их не различает ВООБЩЕ…
    assert long_row["walk_names"] == short_row["walk_names"] == 12, (
        long_row["walk_names"], short_row["walk_names"])
    #: …а ОСЬ РАЗМЕРА ИМЕНИ различает.
    assert long_row["name_chars"] > 1200, long_row["name_chars"]
    assert short_row["name_chars"] < 40, short_row["name_chars"]


def test_the_two_name_units_are_carried_by_different_keys(tmp_path):
    """Кириллица в ИМЕНИ: символы и байты расходятся — одна сумма была бы без
    единицы, а `os.listdir(bytes)` отдаёт БАЙТЫ (замер 30.12)."""
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    ru = rows["enforce_delivery_gets_cyrillic_names"]
    raw = rows["enforce_delivery_lists_names_as_bytes"]
    #: Текстовое имя кладётся в СИМВОЛЫ и только в них…
    assert ru["name_chars"] > 0 and ru["name_bytes"] == 0, ru
    assert ru["name_size_forms"] == {"direntry": 12}, ru["name_size_forms"]
    #: …а байтовое — в БАЙТЫ и только в них.
    assert raw["name_bytes"] > 0 and raw["name_chars"] == 0, raw
    assert raw["name_size_forms"] == {"bytes": 12}, raw["name_size_forms"]


def test_the_name_volume_threshold_is_about_names_not_contents(tmp_path):
    """Порог ДЕВЯТОЙ оси берётся ДРУГОЙ дверью, и числа эти РАЗНЫЕ.

    Сравни объём имён с объёмом содержимого — и мера равняла бы имя файла с
    его текстом. На живой нагрузке эти два числа расходятся на порядки.
    """
    root, pages = _fake_tree(tmp_path)
    names_chars, names_bytes = ticc.payload_name_volume(pages)
    body_chars, body_bytes, _why = ticc.payload_volume(pages)
    #: Имена восьми страниц — по четыре символа (`0.md`), содержимое — по одному.
    assert (names_chars, names_bytes) == (32, 32), (names_chars, names_bytes)
    assert (body_chars, body_bytes) == (8, 8), (body_chars, body_bytes)
    assert names_chars != body_chars, (names_chars, body_chars)


def test_the_name_volume_door_pays_on_no_axis_it_judges(tmp_path):
    """Дверь порога не открывает файлов и не перечисляет каталогов.

    `payload_volume` символьной половиной ЧИТАЕТ файлы, и потому её зовут вне
    окна счёта. У этой двери такого ограничения нет — и это ЗАМЕР: счётчики
    стоят, а числа их не двигаются ни на единицу.
    """
    root, pages = _fake_tree(tmp_path)
    opens, walks = [], []
    restore_walk, named, missing = ticc.install_walk_counters(walks.append)
    before_open = io.open
    try:
        io.open = lambda *a, **k: (opens.append(a), before_open(*a, **k))[1]
        ticc.payload_name_volume(pages)
    finally:
        io.open = before_open
        restore_walk()
    assert named and not missing, (named, missing)
    assert opens == [], opens
    assert walks == [], walks


def test_the_name_volume_axis_is_unmeasured_when_nobody_asked_it():
    """Сток не подан ⇒ «имён на ноль символов» было бы молчанием под видом замера."""
    kind, why = ticc.name_volume_verdict_for(0, 0, 0, 0, 0, None, None,
                                             65, 32, 8, 4, "ok", False)
    assert kind == "unmeasured" and "НЕ СПРОШЕНА" in why, why
    #: Обратная половина: ось СПРОШЕНА — род отвечает своим словом.
    assert ticc.name_volume_verdict_for(0, 0, 0, 0, 0, None, None, 65, 32,
                                        8, 4, "ok", True)[0] == "no_name_volume"


def test_an_unwrapped_enumeration_mutes_the_name_volume_axis():
    """Форма ПЕРЕЧИСЛЕНИЯ не раскрыта ⇒ имена могли прийти МИМО счёта."""
    kind, why = ticc.name_volume_verdict_for(99, 0, 0, 1, 1, 99, 0,
                                             65, 32, 8, 4, "ok", True)
    assert kind == "unmeasured" and "НЕ РАСКРЫТА" in why, (kind, why)
    #: Обратная половина: та же сцена БЕЗ нераскрытой формы даёт предмет.
    assert ticc.name_volume_verdict_for(99, 0, 0, 1, 0, 99, 0, 65, 32,
                                        8, 4, "ok", True)[0] == "tree_name_volume"


def test_a_name_size_that_cannot_be_taken_mutes_the_axis():
    """РАЗМЕР ИМЕНИ НЕ ВЗЯТ ⇒ объём был бы НИЖНЕЙ границей под видом объёма."""
    kind, why = ticc.name_volume_verdict_for(99, 0, 1, 1, 0, 99, 0,
                                             65, 32, 8, 4, "ok", True)
    assert kind == "unmeasured" and "РАЗМЕР НЕ ВЗЯТ" in why, (kind, why)


def test_the_name_volume_axis_is_unmeasured_without_the_differential():
    """Без второй нагрузки «от набора НЕ зависит» и «растёт с ним» НЕРАЗЛИЧИМЫ."""
    kind, why = ticc.name_volume_verdict_for(99, 0, 0, 1, 0, None, None,
                                             65, 32, 8, None, "ok", True)
    assert kind == "unmeasured" and "дифференциал" in why, (kind, why)


def test_an_abandoned_enumeration_mutes_a_CLEAN_name_volume_verdict():
    """ОДИННАДЦАТАЯ ось (ADR-1365): брошенное перечисление ⇒ «чисто» НЕ ВЫДАЁТСЯ.

    Объём ПОЛУЧЕННЫХ имён у брошенного перечисления есть НИЖНЯЯ ГРАНИЦА того,
    что каталог СОДЕРЖАЛ. Объявить на ней «✅ имена по набору» значило бы
    угадать в сторону дешевизны — fail-OPEN, тише красного и потому опаснее.
    """
    #: Постоянной части нет (объём ровно по набору) ⇒ до ADR-1365 род был
    #: `name_volume_scaled`, то есть ЧИСТЫЙ. Та же сцена с брошенным
    #: перечислением обязана стать НЕ ИЗМЕРЕНО с НАЗВАННОЙ причиной.
    kind, why = ticc.name_volume_verdict_for(8, 0, 0, 1, 0, 8, 0,
                                            65, 32, 8, 8, "ok", True, 1)
    assert kind == "unmeasured", (kind, why)
    assert "БРОШЕНО" in why and "НИЖНЯЯ ГРАНИЦА" in why, why
    #: ОБРАТНАЯ половина: ТА ЖЕ сцена с ИСЧЕРПАННЫМИ перечислениями отвечает
    #: ЧИСТЫМ родом — иначе проба краснела бы на ВЕРНОМ состоянии. Какой
    #: именно из двух чистых родов, решает порог, и УГАДЫВАТЬ его здесь нечего:
    #: утверждение пробы — «род чистый», а не «род вот этот».
    clean = ticc.name_volume_verdict_for(8, 0, 0, 1, 0, 8, 0, 65, 32,
                                         8, 8, "ok", True, 0)[0]
    assert clean in ("name_volume_small", "name_volume_scaled"), clean


def test_an_abandoned_enumeration_does_NOT_mute_a_FINDING():
    """АСИММЕТРИЯ: нижняя граница находку УСИЛИВАЕТ, а не гасит.

    Настоящий объём не МЕНЬШЕ полученного, поэтому дверь, уже перешагнувшая
    порог, перешагнула бы его и при полном перечислении. Погасить находку
    брошенностью значило бы ошибиться в сторону «чисто» — ровно наоборот тому,
    ради чего ось заведена.
    """
    kind, why = ticc.name_volume_verdict_for(99, 0, 0, 1, 0, 99, 0,
                                            65, 32, 8, 4, "ok", True, 7)
    assert kind == "tree_name_volume", (kind, why)
    #: Оговорка НЕ ПРОПАДАЕТ: читатель обязан узнать, что число — граница.
    assert "БРОШЕНО" in why, why


def test_an_abandoned_enumeration_that_handed_no_name_is_not_a_measured_zero():
    """Ноль ПОЛУЧЕННОГО при неизвестном каталоге ≠ ЗАМЕР НУЛЯ (инв. #17)."""
    kind, why = ticc.name_volume_verdict_for(0, 0, 0, 0, 0, 0, 0,
                                            65, 32, 8, 4, "ok", True, 1)
    assert kind == "unmeasured" and "БРОШЕНО" in why, (kind, why)
    #: Обратная половина — она же ЗАМЕР НУЛЯ: ничего не брошено ⇒ род чистый.
    assert ticc.name_volume_verdict_for(0, 0, 0, 0, 0, 0, 0, 65, 32,
                                        8, 4, "ok", True, 0)[0] == \
        "no_name_volume"


def test_the_abandoned_rod_is_REACHABLE_on_the_probers_own_doors(tmp_path):
    """Род ДОСТИЖИМ, и это ЗАМЕР: ветка, которой не бывает, подлежит СНЯТИЮ.

    Замер 30.12 на 13 живых дверях дал «брошено 0» — то есть предмет оси
    СЕГОДНЯ пуст. Пустой предмет делает обязательным именно этот контроль:
    без него ветка была бы недостижимой, а такие СНИМАЮТ (урок M15, #1521).
    """
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "b.txt").write_text("y")
    seen = {"ab": 0, "exh": 0}

    def names(door, *, got=0, exhausted=0, abandoned=0, unwrapped=0,
              size=None, unit=None, form=None):
        seen["ab"] += abandoned
        seen["exh"] += exhausted

    restore, named, missing = ticc.install_walk_counters(
        lambda _n: None, names=names)
    try:
        assert named and not missing, (named, missing)
        with os.scandir(tmp_path) as it:
            for _entry in it:
                break                      #: БРОСАЕМ до конца — вот и род
        list(os.scandir(tmp_path))         #: а это — ИСЧЕРПАНО, для контраста
    finally:
        restore()
    assert seen == {"ab": 1, "exh": 1}, seen


def test_BOTH_name_volume_call_sites_ask_about_completeness():
    """Забытый ВТОРОЙ сайт — половина починки, и она тиха (ADR-1075).

    Умолчание ``abandoned=0`` есть ПРЕТЕНЗИЯ «ничего не брошено». Сайт, её не
    передавший, объявлял бы эту претензию ЗА наблюдение, которого не видел, —
    и молчал бы ровно там, где ось заведена. Меряется AST, а не подстрокой:
    имя оси встречается и в прозе докстринга.
    """
    tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
    calls = [n for n in ast.walk(tree)
             if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Name)
             and n.func.id == "name_volume_verdict_for"]
    assert len(calls) == 2, [ast.unparse(c.func) for c in calls]
    #: Вход ТРЕЙЛИНГОВЫЙ и позиционный (как `read_peeked` у восьмой оси),
    #: поэтому спрашивается ЧИСЛО аргументов, а не имя ключа. Сколько их
    #: ДОЛЖНО быть, спрашивается У САМОЙ ДВЕРИ: выписанное из головы число
    #: есть догадка, и первая редакция этой пробы на ней и ошиблась — назвала
    #: 15 при настоящих 14 и доложила о СВОЕЙ недостаче как о дефекте сайта.
    door = next(n for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef)
                and n.name == "name_volume_verdict_for")
    want = len(door.args.args)
    assert door.args.args[-1].arg == "abandoned", door.args.args[-1].arg
    for call in calls:
        assert len(call.args) == want, (
            f"сайт строки {call.lineno} передаёт {len(call.args)} аргумент(ов) "
            f"из {want} — ось ПОЛНОТЫ ему не задана")


def test_a_door_that_enumerates_nothing_has_a_measured_zero_name_volume():
    """ЗАМЕР НУЛЯ штатен: дверь, не перечислившая каталогов, имён не получала."""
    kind, why = ticc.name_volume_verdict_for(0, 0, 0, 0, 0, 0, 0,
                                             65, 32, 8, 4, "ok", True)
    assert (kind, why) == ("no_name_volume", ""), (kind, why)


def test_the_name_volume_axis_scales_with_the_payload(tmp_path):
    """ОБРАТНАЯ половина предмета: объём имён РАСТЁТ вместе с набором."""
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    rows = _rows(got)
    scaled = rows["enforce_delivery_gets_names_per_page"]
    fixed = rows["enforce_delivery_gets_long_names"]
    #: Пропорциональная дверь предметом НЕ является…
    assert scaled["name_volume_kind"] == "name_volume_scaled", scaled
    #: …а постоянная — является, и это РАЗНЫЕ роды на одной нагрузке.
    assert fixed["name_volume_kind"] == "tree_name_volume", fixed


def test_a_name_volume_subject_alone_yields_one_not_zero():
    """Код возврата спрашивает и ДЕВЯТУЮ ось: иначе предмет вернул бы 0."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "name_volume_kind": "tree_name_volume"}]}
    assert ticc.exit_code_for(report) == ticc.FOUND_EXIT
    #: Обратная половина: тот же ряд БЕЗ находки девятой оси даёт ноль.
    report["rows"][0]["name_volume_kind"] = "name_volume_scaled"
    assert ticc.exit_code_for(report) == ticc.CLEAN_EXIT


def test_an_unmeasured_name_volume_axis_alone_yields_two():
    """НЕ ИЗМЕРЕНО девятой оси нулём НЕ считается."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "name_volume_kind": "unmeasured"}]}
    assert ticc.exit_code_for(report) == ticc.UNMEASURED_EXIT


def test_the_child_measurement_carries_the_name_volume_axis_too(tmp_path):
    """Ключи ДЕВЯТОЙ оси доезжают из дочернего замера НЕПУСТЫМИ.

    Не доедут — у оси останется ОДНА точка, и род каждой двери станет
    `unmeasured` по вине самой меры.
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    counts, why = ticc._child_tree_counts(root, "fake_delivery.py",
                                          ticc.half_payload(pages))
    assert counts is not None, why
    seen = counts["enforce_delivery_gets_long_names"]
    assert seen["name_chars"] > 1200, seen
    assert seen["name_bytes"] == 0, seen


def test_the_report_prints_the_name_volume_beside_the_count(tmp_path):
    """Счёт имён печатается РЯДОМ с объёмом: читатель обязан видеть ОБА.

    Он и есть та мера, которую ось победила; спрячь его — и «имён 30 000»
    снова читалось бы как ответ о цене.
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    #: Ключи охвата `render` берёт у `main`, а не у `measure` — без них проба
    #: падала бы на `KeyError`, то есть отвечала бы о СВОЕЙ недостаче под видом
    #: находки о печати (дефект первой редакции этой пробы, найден прогоном).
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "payload_globs": [], "payload_files": len(pages)})
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    text = ticc.render(got)
    assert "объём ИМЁН: символов" in text, text[:400]
    assert "имён ШТУК" in text, text[:400]
    assert "порог оси РАЗМЕРА ИМЁН" in text, text[:400]
    assert "итог по родам РАЗМЕРА ИМЁН" in text, text[:400]
    assert "по оси РАЗМЕРА ИМЁН" in text, text[:400]


def test_few_huge_names_enter_the_subject_by_the_ninth_axis_alone(tmp_path):
    """РАЗЛИЧАЮЩАЯ сцена ВИЛКИ: дверь, которую видит ТОЛЬКО девятая ось.

    Мало имён, но огромных: ось ИМЁН считает ШТУКИ и зовёт такую дверь мелочью,
    ось РАЗМЕРА ИМЕНИ зовёт её ПРЕДМЕТОМ. Без этой сцены предмет девятой оси в
    КАЖДОЙ сцене совпадал с предметом оси имён, и снятие её из ОБЪЕДИНЕНИЯ не
    меняло ничего — мутация выживала при верном коде (замер M14, цикл #1550).
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    row = _rows(got)["enforce_delivery_gets_few_huge_names"]
    #: Ось ИМЁН (штуки) предметом её НЕ зовёт…
    assert row["walk_names"] == 3, row
    assert row["names_kind"] != "tree_names", row["names_kind"]
    #: …а ось РАЗМЕРА ИМЕНИ — зовёт.
    assert row["name_chars"] == 600, row["name_chars"]
    assert row["name_volume_kind"] == "tree_name_volume", row
    #: Предмет ТОЛЬКО девятой оси — утверждается ПОИМЁННО по всем девяти родам,
    #: иначе «её видит только девятая» осталось бы словами.
    other = (row.get("kind") == "tree_index"
             or row.get("walk_kind") == "tree_walk"
             or row.get("names_kind") == "tree_names"
             or row.get("spawn_kind") == "child_enum"
             or row.get("records_kind") == "child_records"
             or row.get("parses_kind") == "tree_parse"
             or row.get("volume_kind") == "tree_volume"
             or row.get("read_volume_kind") == "tree_read_volume")
    assert not other, row
    #: И она доходит до ОБЪЕДИНЕНИЯ — утверждается ЧИСЛО вилки, а не появление
    #: имени в тексте: имя печатается в построчном перечне при ЛЮБОМ составе
    #: объединения, поэтому «имя есть в отчёте» мутацию НЕ ВИДИТ (дефект первой
    #: редакции этой пробы, найден прогоном M14).
    subject = {r["door"] for r in got["rows"]
               if r.get("kind") == "tree_index"
               or r.get("walk_kind") == "tree_walk"
               or r.get("names_kind") == "tree_names"
               or r.get("spawn_kind") == "child_enum"
               or r.get("records_kind") == "child_records"
               or r.get("parses_kind") == "tree_parse"
               or r.get("volume_kind") == "tree_volume"
               or r.get("read_volume_kind") == "tree_read_volume"
               or r.get("name_volume_kind") == "tree_name_volume"
               #: ⚠️ НАМЕРЕННАЯ правка ADR-1364 (инв. #16: проверка УСИЛЕНА, а
               #: не ослаблена). Осей стало ДЕСЯТЬ, и пересчёт, не знающий
               #: десятой, разошёлся бы с НАПЕЧАТАННОЙ вилкой на дверь
               #: `enforce_delivery_hands_a_point_child_a_fat_stream`, которая
               #: входит в объединение ТОЛЬКО десятой осью. Проба покраснела
               #: ВЕРНО — класс «вырос перечень обязательных осей», дословно
               #: четыре правки #1550, — и чинится она ПЕРЕСЧЁТОМ, а не
               #: ослаблением: утверждение «напечатанное число равно моему
               #: пересчёту» стало строже ещё на одну ось. Обоснование — здесь,
               #: в ADR-1364 и в журнале цикла #1551.
               or r.get("record_volume_kind") == "tree_record_volume"
               #: ⚠️ **Намеренная правка ADR-1366 (инв. #16), тот же класс и
               #: та же починка:** осей стало ОДИННАДЦАТЬ в объединении, и
               #: пересчёт, не знающий ДВЕНАДЦАТОЙ, разошёлся бы с
               #: НАПЕЧАТАННОЙ вилкой (замер: 41 против 38). Утверждение
               #: «напечатанное число равно моему пересчёту» стало строже ещё
               #: на одну ось. Обоснование — здесь, в ADR-1366 и в журнале
               #: цикла #1553.
               or r.get("spawn_work_kind") == "child_work_dominates"}
    assert "enforce_delivery_gets_few_huge_names" in subject, sorted(subject)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "payload_globs": [], "payload_files": len(pages)})
    printed = re.search(r"ВИЛКА населения предмета: (\d+) …", ticc.render(got))
    assert printed is not None, ticc.render(got)[-600:]
    assert int(printed.group(1)) == len(subject), (printed.group(1),
                                                   sorted(subject))


def test_the_threshold_door_decides_the_kind_of_a_middling_door(tmp_path):
    """РАЗЛИЧАЮЩАЯ сцена ПОРОГА: подмени дверь порога — и род СМЕНИТСЯ.

    Двадцать символов имён лежат МЕЖДУ объёмом СОДЕРЖИМОГО набора (8) и
    объёмом его ИМЁН (32). Без такой двери обе мерки давали один и тот же род
    у каждой двери, и подмена порога на чужой выживала (замер M9, цикл #1550).
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    row = _rows(got)["enforce_delivery_gets_middling_names"]
    assert row["name_chars"] == 20, row["name_chars"]
    #: При ВЕРНОМ пороге (объём ИМЁН набора = 32) это МЕЛОЧЬ…
    assert got["name_volume_chars"] == 32, got["name_volume_chars"]
    assert row["name_volume_kind"] == "name_volume_small", row
    #: …а при ЧУЖОМ (объём СОДЕРЖИМОГО набора = 8) стало бы ПРЕДМЕТОМ.
    body_chars, _b, _w = ticc.payload_volume(pages)
    assert body_chars == 8, body_chars
    kind, _why2 = ticc.name_volume_verdict_for(
        row["name_chars"], row["name_bytes"], row["name_sizeless"],
        row["walk_names"], row["names_unwrapped"],
        row["name_chars_half"], row["name_bytes_half"],
        body_chars, body_chars, len(pages),
        got["differential"]["pages_half"], "ok", True)
    assert kind == "tree_name_volume", kind


def test_a_name_of_an_unknown_form_reaches_the_tally_as_a_third_outcome(
        tmp_path, monkeypatch):
    """ТРЕТИЙ ИСХОД доходит ДО СЧЁТА, а не только до двери размера.

    Ни одна из ТРЁХ объявленных дверей формы, которой мера не знает, не отдаёт
    (ЗАМЕР 30.12), поэтому ветка `name_sizeless` в СТОКЕ недостижима ничем,
    кроме подмены двери ДО установки счётчиков. Без этой сцены мутация
    «считать нераскрытую форму нулём» ВЫЖИВАЕТ (замер M5, цикл #1550), и объём
    поехал бы НИЖНЕЙ ГРАНИЦЕЙ под видом объёма.
    """
    root, pages = _fake_tree(tmp_path, walkdirs=12)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    #: Подменяется `os.listdir`, а НЕ `os.scandir`: сам прибор `os.listdir` не
    #: зовёт ни разу (ЗАМЕР), поэтому подмена задевает ровно двери сцены и не
    #: двигает ни одного чужого числа.
    monkeypatch.setattr(os, "listdir", lambda *a, **k: [object(), object()])
    row = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))[
        "enforce_delivery_lists_names_as_bytes"]
    assert row["walk_names"] == 2, row
    #: Размер НЕ ВЗЯТ у обоих, и это ОТДЕЛЬНОЕ число, а не ноль объёма.
    assert row["name_sizeless"] == 2, row
    assert (row["name_chars"], row["name_bytes"]) == (0, 0), row
    assert row["name_size_forms"] == {"object": 2}, row["name_size_forms"]


# ─── ДЕСЯТАЯ ось (ADR-1364): РАЗМЕР ЗАПИСИ ──────────────────────────────────

def test_the_stream_size_door_answers_by_form_not_by_duck_typing():
    """ЕДИНСТВЕННАЯ дверь размера потока: форма спрашивается ПО ТИПУ.

    Замер 30.12 (python 3.13.11): ``Popen.communicate`` отдаёт РОВНО ``str``
    либо ``bytes``, и обе формы проверяются ЗДЕСЬ своим утверждением, а не
    одним «что-нибудь вернулось».
    """
    assert ticc.child_stream_size("щщщ") == (ticc.RVOL_SIZED, 3, "chars", "")
    assert ticc.child_stream_size(b"BBBB") == (ticc.RVOL_SIZED, 4, "bytes", "")


def test_an_uncaptured_side_is_a_measured_zero_not_a_silence():
    """⚠️ ПРЕДМЕТ различия со вторым исходом, и слить их нельзя.

    ``None`` означает, что канал НЕ ПЕРЕХВАЧЕН: ребёнок писал в унаследованный
    дескриптор, и дверь доставки за эти байты НЕ ПЛАТИЛА ни одним. Это ЗАМЕР
    НУЛЯ на её оси. Форма же, которой мера не знает, означает, что байты через
    дверь ПРОШЛИ, а сколько их — неизвестно: объём стал бы НИЖНЕЙ ГРАНИЦЕЙ.
    """
    outcome, size, unit, why = ticc.child_stream_size(None)
    assert (outcome, size, unit) == (ticc.RVOL_UNCAPTURED, None, None)
    assert "НЕ ЗАХВАЧЕНА" in why, why
    #: Обратная половина: ПРИСУТСТВУЮЩИЙ поток неизвестной формы — ДРУГОЙ исход.
    outcome2, size2, unit2, why2 = ticc.child_stream_size(object())
    assert (outcome2, size2, unit2) == (ticc.RVOL_UNKNOWN_FORM, None, None)
    assert outcome2 != outcome, (outcome, outcome2)
    assert "НЕ РАСКРЫТА" in why2, why2


def test_the_record_volume_door_pays_on_no_axis_it_judges():
    """Дверь размера потока не открывает файлов, не обходит и не порождает.

    Поток УЖЕ прочитан дверью доставки и лежит у неё в памяти: прочитай мера
    канал сама — ребёнок отдал бы двери ПУСТОТУ, то есть мера сломала бы
    измеряемое (дословно `len(list(it))` у оси имён). Это ЗАМЕР: счётчики
    стоят, а числа их не двигаются ни на единицу.
    """
    opens, walks, spawns = [], [], []
    restore_walk, named, missing = ticc.install_walk_counters(walks.append)
    restore_spawn, snamed, smissing = ticc.install_spawn_counter(spawns.append)
    before_open = io.open
    try:
        io.open = lambda *a, **k: (opens.append(a), before_open(*a, **k))[1]
        ticc.child_stream_size(b"B" * 100000)
        ticc.child_stream_size("щ" * 100000)
    finally:
        io.open = before_open
        restore_spawn()
        restore_walk()
    assert named and not missing, (named, missing)
    assert snamed and not smissing, (snamed, smissing)
    assert opens == [], opens
    assert walks == [], walks
    assert spawns == [], spawns


def test_the_record_volume_tally_is_zeroed_by_the_door_that_declares_it():
    """Ключи ДЕСЯТОЙ оси объявлены ТАМ ЖЕ, где обнуляются.

    Разойдись объявление с обнулением — счёт двери стал бы НАРАСТАЮЩИМ ИТОГОМ
    по всем предыдущим, то есть ось начала бы отвечать о СОСЕДЯХ (ровно так
    29.12 поползли `names_exhausted`/`names_abandoned`).
    """
    keys = ticc.fresh_tally()
    for want in ("record_chars", "record_bytes", "record_sizeless",
                 "record_sides", "record_observed", "record_size_forms"):
        assert want in keys, want


def test_twenty_fat_records_are_told_apart_from_twenty_empty_ones(tmp_path):
    """ПРЕДМЕТ ОСИ: у обеих дверей записей РОВНО 20, а цена разная в сотню раз.

    Равенство счёта здесь НЕСУЩЕЕ. Разойдись потоки ещё и числом записей — и
    мутация «считать записи вместо байтов» ВЫЖИЛА БЫ: оба числа изменились бы
    заодно, и проба не различила бы, на какое из них смотрит прибор.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    fat = rows["enforce_delivery_asks_a_child_for_a_fat_stream"]
    lean = rows["enforce_delivery_asks_a_child_for_many_records"]
    #: ОСЬ ЗАПИСЕЙ их не различает ВООБЩЕ…
    assert fat["child_records"] == lean["child_records"] == 20, (
        fat["child_records"], lean["child_records"])
    #: …а ОСЬ РАЗМЕРА ЗАПИСИ различает, и в сотню раз.
    #: ⚠️ Абсолютной границы у ТОЩЕГО потока здесь НЕТ намеренно: первая
    #: редакция пробы утверждала `< 20000`, а ЗАМЕР дал 20480 — `tarfile`
    #: пишет блоками по 512 байт, и граница была ДОГАДКОЙ, не мерой.
    #: Утверждение оси — ОТНОШЕНИЕ при РАВНОМ числе записей, и его проба
    #: утверждает ниже; абсолютное число о предмете не говорит ничего.
    assert fat["record_bytes"] > 80000, fat["record_bytes"]
    assert fat["record_bytes"] > 4 * lean["record_bytes"], (
        fat["record_bytes"], lean["record_bytes"])
    #: Сторон с ВЗЯТЫМ размером ДВЕ (вход и выход), и это ОТДЕЛЬНОЕ число:
    #: без него «каналы не перехвачены» было бы неотличимо от «поток пуст».
    assert fat["record_sides"] == 2, fat["record_sides"]


def test_the_two_stream_units_are_carried_by_different_keys(tmp_path):
    """Кириллица в ПОТОКЕ: символы и байты расходятся — одна сумма была бы
    величиной без единицы, а `communicate` в текстовом ладу отдаёт `str`."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    rows = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))
    text = rows["enforce_delivery_asks_a_child_in_text_mode"]
    raw = rows["enforce_delivery_asks_a_child_for_a_fat_stream"]
    #: Текстовый поток кладётся в СИМВОЛЫ и только в них…
    assert text["record_chars"] >= 3000, text["record_chars"]
    assert text["record_bytes"] == 0, text
    #: …а двоичный — в БАЙТЫ и только в них.
    assert raw["record_bytes"] > 0 and raw["record_chars"] == 0, raw


def test_the_record_volume_threshold_is_about_contents_not_names(tmp_path):
    """Порог ДЕСЯТОЙ оси берёт дверь СОДЕРЖИМОГО, а не ИМЁН.

    Порог имён был бы здесь на три порядка меньше — предметом стала бы КАЖДАЯ
    дверь, породившая процесс, а порог, при котором предмет есть у всех, не
    называет предметом НИКОГО. Различающая дверь лежит МЕЖДУ двумя порогами:
    подмени дверь — и род её СМЕНИТСЯ, а у всех прочих нет.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    row = _rows(got)["enforce_delivery_hands_a_child_a_middling_stream"]
    assert row["record_bytes"] == 20, row["record_bytes"]
    #: При ВЕРНОМ пороге (объём СОДЕРЖИМОГО набора = 8) это ПРЕДМЕТ…
    assert got["record_volume_bytes"] == 8, got["record_volume_bytes"]
    assert row["record_volume_kind"] == "tree_record_volume", row
    #: …а при ЧУЖОМ (объём ИМЁН набора = 32) стало бы МЕЛОЧЬЮ.
    name_chars, name_bytes = ticc.payload_name_volume(pages)
    assert name_bytes == 32, name_bytes
    kind, _why = ticc.record_volume_verdict_for(
        row["record_chars"], row["record_bytes"], row["record_sizeless"],
        row["record_sides"], row["spawns"], row["record_observed"],
        row["record_chars_half"], row["record_bytes_half"],
        name_chars, name_bytes, len(pages),
        got["differential"]["pages_half"], "ok", True)
    assert kind == "record_volume_small", kind


def test_an_undeclared_stream_form_is_measured_by_the_tenth_axis(tmp_path):
    """⚠️ ДОКАЗАТЕЛЬСТВО, что ось ДЕСЯТАЯ, а не переименованная девятая.

    Размеру потока ФОРМА не нужна вовсе, тогда как счёт записей требует знать,
    строки это или `tar`. Дверь, чьей формы ни один перечень не объявил, у оси
    ЗАПИСЕЙ есть НЕ ИЗМЕРЕНО, а у этой — обычный ИЗМЕРЕННЫЙ объём. Одно
    наблюдение, два ЧЕСТНЫХ и РАЗНЫХ ответа.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    row = _rows(got)["enforce_delivery_asks_a_child_of_an_undeclared_form"]
    assert row["records_unknown_form"] >= 1, row
    assert row["records_kind"] == "unmeasured", row["records_kind"]
    #: А ось РАЗМЕРА ПОТОКА ОТВЕТИЛА: стороны показаны, форма раскрыта.
    assert row["record_sizeless"] == 0, row
    assert row["record_observed"] == row["spawns"] >= 1, row
    assert row["record_volume_kind"] != "unmeasured", row["record_volume_kind"]


def test_an_uncaptured_stream_is_zero_for_volume_and_unmeasured_for_records(
        tmp_path):
    """Второй случай того же расхождения, и он ОБРАТНОГО знака.

    Поток НЕ ЗАХВАЧЕН: сколько ЗАПИСЕЙ ребёнок отдал, мера не знает (ось
    записей честно молчит), а через дверь ДОСТАВКИ не прошло ни байта — и это
    ЗАМЕР НУЛЯ, а не немота.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    row = _rows(got)["enforce_delivery_asks_a_child_without_capturing"]
    assert row["records_uncaptured"] >= 1, row
    assert row["records_kind"] == "unmeasured", row["records_kind"]
    assert row["record_sides"] == 0, row
    assert row["record_volume_kind"] == "no_record_volume", row


def test_a_stream_read_past_the_counted_door_mutes_the_tenth_axis(tmp_path):
    """ЧЕГО ось НЕ ПРОЩАЕТ: порождение мимо посчитанной двери ВЫВОДА.

    Канал дверь читала САМА, и сколько байт через него прошло, мера не знает:
    это НЕ ИЗМЕРЕНО, а не ноль. Выдай его замером нуля — и дверь, тянущая
    поток в обход `communicate`, вышла бы «бесплатной».
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    row = _rows(got)["enforce_delivery_reads_the_channel_itself"]
    assert row["record_observed"] < row["spawns"], row
    assert row["record_volume_kind"] == "unmeasured", row
    assert "НЕ ПРОШЛО посчитанную" in row["record_volume_why"], row


def test_a_stream_of_an_unknown_form_reaches_the_tally_as_a_third_outcome(
        tmp_path, monkeypatch):
    """ТРЕТИЙ ИСХОД доходит ДО СЧЁТА, а не только до двери размера.

    ``communicate`` ни str, ни bytes не нарушает НИКОГДА (ЗАМЕР 30.12), поэтому
    ветка `record_sizeless` в СТОКЕ недостижима ничем, кроме подмены двери ДО
    установки счётчиков. Без этой сцены мутация «считать нераскрытую форму
    нулём» ВЫЖИВАЕТ, и объём поехал бы НИЖНЕЙ ГРАНИЦЕЙ под видом объёма.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    real = subprocess.Popen.communicate

    def odd(self, input=None, timeout=None):                    # noqa: A002
        real(self, input=input, timeout=timeout)
        return object(), b""

    monkeypatch.setattr(subprocess.Popen, "communicate", odd)
    row = _rows(ticc.measure(root, "fake_delivery.py", pages, mod))[
        "enforce_delivery_asks_a_child_for_a_fat_stream"]
    #: Размер НЕ ВЗЯТ у stdout, и это ОТДЕЛЬНОЕ число, а не ноль объёма.
    assert row["record_sizeless"] >= 1, row
    assert any(k.endswith(":" + ticc.RVOL_UNKNOWN_FORM)
               for k in row["record_size_forms"]), row["record_size_forms"]
    kind, why = ticc.record_volume_verdict_for(
        row["record_chars"], row["record_bytes"], row["record_sizeless"],
        row["record_sides"], row["spawns"], row["record_observed"], 0, 0,
        8, 8, len(pages), 4, "ok", True)
    assert kind == "unmeasured", kind
    assert "ФОРМА НЕ РАСКРЫТА" in why, why


def test_the_record_volume_axis_is_unmeasured_when_nobody_asked_it():
    """«Не спрашивали» и «потока ноль» — РАЗНЫЕ утверждения (инв. #17)."""
    kind, why = ticc.record_volume_verdict_for(
        0, 0, 0, 0, 0, 0, None, None, 8, 8, 8, 4, "ok", asked=False)
    assert kind == "unmeasured", kind
    assert "НЕ СПРОШЕНА" in why, why


def test_the_record_volume_axis_is_unmeasured_without_the_differential():
    """По ОДНОЙ точке «от набора не зависит» и «растёт с ним» НЕРАЗЛИЧИМЫ."""
    kind, why = ticc.record_volume_verdict_for(
        5000, 0, 0, 2, 1, 1, None, None, 8, 8, 8, 4, "ok", True)
    assert kind == "unmeasured", kind
    assert "дифференциал" in why, why


def test_a_door_that_spawns_nothing_has_a_measured_zero_stream_volume():
    """ЗАМЕРОВ НУЛЯ ДВА, и первый не схлопывается во второй."""
    kind, _why = ticc.record_volume_verdict_for(
        0, 0, 0, 0, 0, 0, 0, 0, 8, 8, 8, 4, "ok", True)
    assert kind == "no_spawn_volume", kind
    #: Обратная половина: порождала и НЕ ПОЛУЧИЛА — ДРУГОЙ род.
    kind2, _why2 = ticc.record_volume_verdict_for(
        0, 0, 0, 0, 1, 1, 0, 0, 8, 8, 8, 4, "ok", True)
    assert kind2 == "no_record_volume", kind2
    assert kind2 != kind, (kind, kind2)


def test_the_record_volume_axis_scales_with_the_payload(tmp_path):
    """ОБРАТНАЯ половина: поток РАСТЁТ вместе с набором — предметом это не
    является, и назвать его предметом значило бы краснеть на ВЕРНОМ."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    row = _rows(got)["enforce_delivery_asks_a_child_for_records_per_page"]
    assert row["record_bytes"] > 0, row
    assert row["record_volume_kind"] == "record_volume_scaled", row


def test_a_record_volume_subject_alone_yields_one_not_zero():
    """Код возврата спрашивает и ДЕСЯТУЮ ось: иначе находка вернула бы 0."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_child_enum",
                        "records_kind": "no_child_enum",
                        "parses_kind": "no_parse", "volume_kind": "no_volume",
                        "read_volume_kind": "no_read_volume",
                        "name_volume_kind": "no_name_volume",
                        "record_volume_kind": "tree_record_volume"}]}
    assert ticc.exit_code_for(report) == ticc.FOUND_EXIT


def test_an_unmeasured_record_volume_alone_yields_two():
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_child_enum",
                        "records_kind": "no_child_enum",
                        "parses_kind": "no_parse", "volume_kind": "no_volume",
                        "read_volume_kind": "no_read_volume",
                        "name_volume_kind": "no_name_volume",
                        "record_volume_kind": "unmeasured"}]}
    assert ticc.exit_code_for(report) == ticc.UNMEASURED_EXIT


def test_the_child_measurement_carries_the_record_volume_axis_too(tmp_path):
    """Ключи ДЕСЯТОЙ оси доезжают из дочернего замера НЕПУСТЫМИ."""
    root, pages = _fake_tree(tmp_path)
    counts, why = ticc._child_tree_counts(root, "fake_delivery.py",
                                          ticc.half_payload(pages))
    assert counts is not None, why
    seen = counts["enforce_delivery_asks_a_child_for_a_fat_stream"]
    assert seen["record_bytes"] > 80000, seen
    assert seen["record_chars"] == 0, seen


def test_the_report_prints_the_stream_volume_beside_the_record_count(tmp_path):
    """Счёт записей печатается РЯДОМ с объёмом: он и есть та мера, которую ось
    победила, и читатель обязан видеть ОБА числа."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "payload_globs": [], "payload_files": len(pages),
                "threshold": len(pages)})
    text = ticc.render(got)
    assert "объём ПОТОКА: символов" in text, text[:400]
    assert "записей ШТУК" in text
    assert "итог по родам РАЗМЕРА ПОТОКА:" in text
    assert "по оси РАЗМЕРА ПОТОКА" in text
    assert "порог оси РАЗМЕРА ПОТОКА" in text


def test_the_tenth_axis_brings_a_door_the_ninth_would_miss(tmp_path):
    """⚠️ РЕШАЮЩЕЕ утверждение о ВИЛКЕ, и оно считает ЧИСЛО, а не ищет имя.

    «Имя двери есть в ОТЧЁТЕ» мутацию НЕ ВИДИТ: имя печатается в построчном
    перечне при ЛЮБОМ составе объединения (находка #1550). Вопрос «дошла ли
    дверь до ОБЪЕДИНЕНИЯ» разрешим ТОЛЬКО ЧИСЛОМ вилки, поэтому проба сама
    собирает предмет по всем ДЕСЯТИ родам и сверяет его мощность с
    напечатанной нижней границей.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    rows = got["rows"]
    row = _rows(got)["enforce_delivery_hands_a_point_child_a_fat_stream"]
    #: Дверь НЕ предмет ни оси ПОРОЖДЕНИЯ, ни оси ЗАПИСЕЙ…
    assert row["spawn_kind"] != "child_enum", row["spawn_kind"]
    assert row["records_kind"] != "child_records", row["records_kind"]
    #: …а ДЕСЯТОЙ — предмет, и в объединение она входит ТОЛЬКО ею.
    assert row["record_volume_kind"] == "tree_record_volume", row
    subject = {r["door"] for r in rows
               if r.get("kind") == "tree_index"
               or r.get("walk_kind") == "tree_walk"
               or r.get("names_kind") == "tree_names"
               or r.get("spawn_kind") == "child_enum"
               or r.get("records_kind") == "child_records"
               or r.get("parses_kind") == "tree_parse"
               or r.get("volume_kind") == "tree_volume"
               or r.get("read_volume_kind") == "tree_read_volume"
               or r.get("name_volume_kind") == "tree_name_volume"
               or r.get("record_volume_kind") == "tree_record_volume"
               #: ⚠️ **Намеренная правка ADR-1366 (инв. #16):** предмет
               #: прибора есть ОБЪЕДИНЕНИЕ осей, и ДВЕНАДЦАТАЯ в него входит.
               #: Не впиши её сюда — и проба сверяла бы НАПЕЧАТАННУЮ вилку со
               #: СВОИМ неполным счётом, то есть краснела бы на ВЕРНОМ коде.
               #: Обоснование — в ADR-1366 и в журнале цикла #1553.
               or r.get("spawn_work_kind") == "child_work_dominates"}
    without_tenth = {r["door"] for r in rows
                     if r.get("kind") == "tree_index"
                     or r.get("walk_kind") == "tree_walk"
                     or r.get("names_kind") == "tree_names"
                     or r.get("spawn_kind") == "child_enum"
                     or r.get("records_kind") == "child_records"
                     or r.get("parses_kind") == "tree_parse"
                     or r.get("volume_kind") == "tree_volume"
                     or r.get("read_volume_kind") == "tree_read_volume"
                     or r.get("name_volume_kind") == "tree_name_volume"}
    assert row["door"] in subject - without_tenth, (
        sorted(subject - without_tenth))
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "payload_globs": [], "payload_files": len(pages),
                "threshold": len(pages)})
    text = ticc.render(got)
    assert f"ВИЛКА населения предмета: {len(subject)} … " in text, [
        ln for ln in text.splitlines() if "ВИЛКА" in ln]


# ─────────────────────────────────────────────────────────────────────────────
# ДВЕНАДЦАТАЯ ось (ADR-1366) — РАЗМЕР ПОРОЖДЕНИЯ: РАБОТА РЕБЁНКА
#
# Шестая и последняя ось РАЗМЕРА. Прежние пять решений объявляли её
# НЕИЗМЕРИМОЙ («родитель не видит РАБОТЫ РЕБЁНКА ни секундами, ни чтениями»),
# и половина посылки ВЕРНА: стенные секунды работой не являются. Неверен был
# ВЫВОД — процессорные секунды ПОЖАТЫХ потомков родителю видны дверью УЧЁТА
# ОС. Каждая проба ниже — положительный контроль ровно на то состояние, ради
# которого ось написана, И обратная половина, где ось обязана МОЛЧАТЬ.
# ─────────────────────────────────────────────────────────────────────────────


def test_the_child_work_door_is_asked_before_it_is_counted():
    """«Умеет ли прибор спросить» — ОТДЕЛЬНЫЙ вопрос (урок `pyflakes`)."""
    take, missing = ticc.install_child_work_meter()
    #: Обратная половина: на ЭТОЙ машине дверь ЕСТЬ, и мера обязана это
    #: сказать, а не молчать про обе стороны одинаково.
    assert missing == [], missing
    assert take is not None
    got, why = take()
    assert why == "", why
    assert isinstance(got, tuple) and len(got) == 2, got
    #: Пропажа двери есть ТРЕТИЙ исход, а не ноль секунд.
    kind, reason = ticc.spawn_work_verdict_for(
        None, None, 0, 0, None, 8, 4, "ok", True,
        doors_missing=("resource.getrusage (нет RUSAGE_CHILDREN)",))
    assert kind == "unmeasured", kind
    assert "НЕ ИЗМЕРЕНО" in reason and "RUSAGE_CHILDREN" in reason, reason


def _lack(reason: str) -> str:
    """Причина пропажи → ИМЕНА, которых у носителя нет. Одна дверь на пробу."""
    head, _, tail = reason.partition("(нет ")
    return tail.rstrip(")").strip()


def test_a_holder_without_RUSAGE_SELF_is_a_THIRD_OUTCOME_not_a_default(
        monkeypatch):
    """Пропажа ЛЮБОГО из двух имён двери учёта — НЕ ИЗМЕРЕНО, а не умолчание.

    ⚠️ Сцена нужна потому, что первый мутационный прогон #1553 назвал дыру:
    мутация «перечень пропаж всегда пуст» ВЫЖИЛА — на ЭТОЙ машине оба имени
    есть, и список пуст и так. Утверждение «прибор спрашивает о НАЛИЧИИ» на
    такой машине не проверяется ничем, кроме носителя, у которого имени НЕТ.
    Это дыра СЦЕНЫ, а не эквивалентный мутант: носитель подменяем, и разница
    ИЗМЕРИМА (урок «эквивалентный мутант ≠ дыра сцены»).
    """
    class _NoSelf:
        RUSAGE_CHILDREN = 1

        @staticmethod
        def getrusage(who):                                   # pragma: no cover
            raise AssertionError("мера не вправе звать дверь, не спросив о ней")

    monkeypatch.setitem(ticc._DOOR_HOLDERS, "resource", _NoSelf)
    take, missing = ticc.install_child_work_meter()
    assert take is None, take
    #: ⚠️ Спрашивается ЧАСТЬ ПРИЧИНЫ «нет …», а не вся строка: ИМЯ ДВЕРИ само
    #: несёт слово `RUSAGE_CHILDREN`, и проверка целой строки отвечала бы на
    #: вопрос «как называется дверь», а не «чего у носителя нет». Первая
    #: редакция этой пробы на том и покраснела — дефект МОЙ, не кода.
    assert missing and _lack(missing[0]) == "RUSAGE_SELF", missing

    #: Обратная половина — носитель, у которого НЕТ ВТОРОГО имени: пропажа
    #: называется ПОИМЁННО, а не «чего-то нет».
    class _NoChildren:
        RUSAGE_SELF = 0

        @staticmethod
        def getrusage(who):                                   # pragma: no cover
            raise AssertionError("мера не вправе звать дверь, не спросив о ней")

    monkeypatch.setitem(ticc._DOOR_HOLDERS, "resource", _NoChildren)
    take2, missing2 = ticc.install_child_work_meter()
    assert take2 is None, take2
    assert missing2 and _lack(missing2[0]) == "RUSAGE_CHILDREN", missing2

    #: И третья половина — МОДУЛЯ НЕТ ВОВСЕ (Windows): тоже третий исход, и
    #: причина у него СВОЯ, а не общая с пропажей имени.
    monkeypatch.setitem(ticc._DOOR_HOLDERS, "resource", None)
    take3, missing3 = ticc.install_child_work_meter()
    assert take3 is None, take3
    assert missing3 and "модуля" in missing3[0], missing3


def test_the_spawn_work_axis_is_unmeasured_when_nobody_asked_it():
    """«Не спрашивали» и «работы ноль» — РАЗНЫЕ утверждения (инв. #17)."""
    kind, why = ticc.spawn_work_verdict_for(
        0.0, 0.0, 0, 0, 0.0, 8, 4, "ok", asked=False)
    assert kind == "unmeasured", kind
    assert "НЕ СПРОШЕНА" in why, why
    #: Обратная половина — тот же нулевой счёт, но ось СПРОШЕНА.
    kind2, _why2 = ticc.spawn_work_verdict_for(
        0.0, 0.0, 0, 0, 0.0, 8, 4, "ok", asked=True)
    assert kind2 == "no_spawn_work", kind2


def test_an_unreaped_child_mutes_the_spawn_work_axis():
    """Работа НЕПОЖАТОГО ребёнка в дельту учёта не попадает ВОВСЕ."""
    kind, why = ticc.spawn_work_verdict_for(
        0.9, 0.01, 1, 2, 0.0, 8, 4, "ok", True)
    assert kind == "unmeasured", kind
    assert "НЕ ПОЖАТО" in why, why
    #: Обратная половина: ТЕ ЖЕ числа при нуле непожатых дают НАХОДКУ, то есть
    #: немота идёт именно от непожатого, а не от самих секунд.
    #: ⚠️ Половина НАГРУЗКИ здесь РАВНА полной намеренно: предмет оси —
    #: ПОСТОЯННАЯ часть, и возьми сцена `cpu_half=0.0`, пересечение вышло бы
    #: ОТРИЦАТЕЛЬНЫМ, то есть обратная половина утверждала бы о ПРОПОРЦИОНАЛЬНОЙ
    #: двери — чистом роде, которого проба не проверяет (дословно находка
    #: #1552 о сцене, ждавшей `name_volume_scaled` при пороге `small`).
    #: ⚠️ ШУМ ОБЪЯВЛЕН ИЗМЕРЕННЫМ НУЛЁМ (ADR-1369): предмет пробы — НЕПОЖАТЫЙ
    #: ребёнок, и без снятия предмета ЧУЖОЙ оси обратная половина пришла бы
    #: `unmeasured` ПО ПРИЧИНЕ ШУМА, то есть СОВПАЛА бы с прямой — ровно то,
    #: что проба и запрещает («немота идёт именно от непожатого»).
    kind2, why2 = ticc.spawn_work_verdict_for(
        0.9, 0.01, 0, 2, 0.9, 8, 4, "ok", True,
        noise=0.0, noise_kind=ticc.SPAWN_WORK_NOISE_MEASURED)
    assert kind2 == "child_work_dominates", (kind2, why2)


def test_a_poisoned_window_mutes_the_HEIR_not_only_the_culprit():
    """Секунды непожатого ребёнка лягут на дельту СЛЕДУЮЩЕЙ двери.

    Погаси ось только у виновника — и наследник получил бы ЧУЖОЕ число под
    видом своего, то есть ось отвечала бы о СОСЕДЕ (дословно дефект
    `names_exhausted`, ползшего нарастающим итогом, #1542).
    """
    kind, why = ticc.spawn_work_verdict_for(
        0.9, 0.01, 0, 2, 0.9, 8, 4, "ok", True, poisoned=True)
    assert kind == "unmeasured", kind
    assert "ОТРАВЛЕНО" in why, why
    #: Обратная половина — ТЕ ЖЕ числа с чистым окном.
    #: ⚠️ ШУМ ОБЪЯВЛЕН ИЗМЕРЕННЫМ НУЛЁМ (ADR-1369) затем, чтобы проба сняла
    #: предмет ЧУЖОЙ оси и утверждала о СВОЁМ — об отравленном окне. Без этого
    #: род пришёл бы `unmeasured` по причине ШУМА, и обратная половина
    #: подтверждала бы не то утверждение, которое проверяет.
    kind2, _ = ticc.spawn_work_verdict_for(
        0.9, 0.01, 0, 2, 0.9, 8, 4, "ok", True, poisoned=False,
        noise=0.0, noise_kind=ticc.SPAWN_WORK_NOISE_MEASURED)
    assert kind2 == "child_work_dominates", kind2


def test_child_seconds_with_zero_counted_spawns_are_not_a_measured_zero():
    """`os.system` даёт пожатого потомка МИМО `subprocess.Popen`.

    Замер 30.12: 0,0722 с ЦПУ при НУЛЕ посчитанных порождений. Выдать это за
    ЗАМЕР НУЛЯ значило бы объявить нулём неизмеренное.
    """
    kind, why = ticc.spawn_work_verdict_for(
        0.0722, 0.01, 0, 0, 0.0, 8, 4, "ok", True)
    assert kind == "unmeasured", kind
    assert "МИМО" in why, why
    #: Обратная половина: секунд НЕТ и порождений НЕТ — это ЗАМЕР НУЛЯ.
    kind2, why2 = ticc.spawn_work_verdict_for(
        0.0, 0.01, 0, 0, 0.0, 8, 4, "ok", True)
    assert kind2 == "no_spawn_work", (kind2, why2)
    assert kind2 != kind


def test_the_spawn_work_axis_is_unmeasured_without_the_differential():
    """По ОДНОЙ точке «от набора не зависит» и «растёт с ним» НЕРАЗЛИЧИМЫ."""
    kind, why = ticc.spawn_work_verdict_for(
        0.5, 0.01, 0, 2, None, 8, 4, "ok", True)
    assert kind == "unmeasured", kind
    assert "дифференциал" in why, why


def test_the_threshold_is_the_doors_OWN_work_not_an_invented_constant():
    """ПОРОГ — собственная работа двери ТОГО ЖЕ окна, и он РЕШАЕТ род.

    Секунды ЦПУ с объёмом набора в байтах не сравнимы (разные единицы), а
    константа была бы выдуманным порогом. Проба двигает ТОЛЬКО порог и ждёт
    РАЗНЫХ родов: совпади они — порог не участвовал бы в вердикте вовсе.
    """
    #: ⚠️ ШУМ ОБЪЯВЛЕН ИЗМЕРЕННЫМ НУЛЁМ (ADR-1369): предмет ЭТОЙ пробы — ПОРОГ,
    #: и без снятия чужого предмета оба рода пришли бы `unmeasured` по причине
    #: шума, то есть совпали бы — ровно то, что проба и запрещает.
    _quiet = {"noise": 0.0, "noise_kind": ticc.SPAWN_WORK_NOISE_MEASURED}
    low, _ = ticc.spawn_work_verdict_for(
        0.40, 0.01, 0, 1, 0.40, 8, 4, "ok", True, **_quiet)
    high, _ = ticc.spawn_work_verdict_for(
        0.40, 9.99, 0, 1, 0.40, 8, 4, "ok", True, **_quiet)
    assert low == "child_work_dominates", low
    assert high == "spawn_work_small", high
    #: Порога НЕТ вовсе ⇒ НЕ ИЗМЕРЕНО, а не «мелочь».
    none_kind, none_why = ticc.spawn_work_verdict_for(
        0.40, None, 0, 1, 0.40, 8, 4, "ok", True, **_quiet)
    assert none_kind == "unmeasured", none_kind
    assert "СОБСТВЕННАЯ" in none_why, none_why


def test_maxrss_is_excluded_and_the_reason_is_NAMED():
    """Величина, которая не складывается, объёмом не является.

    У ``RUSAGE_CHILDREN`` ``ru_maxrss`` есть МАКСИМУМ по пожатым детям, а не их
    сумма, и единица у него платформозависима. Молчаливое исключение было бы
    выдумкой под видом замера (урок ADR-1219 об охвате-константе).
    """
    assert "ru_maxrss" in ticc.SPAWN_WORK_EXCLUDED
    assert "МАКСИМУМ" in ticc.SPAWN_WORK_EXCLUDED
    #: Слагаемые объявлены ЕДИНСТВЕННЫМ перечнем, и `ru_maxrss` в него не
    #: входит — иначе исключение жило бы в двух местах, то есть было бы двумя
    #: правилами.
    assert "ru_maxrss" not in ticc.SPAWN_WORK_FIELDS
    assert set(ticc.SPAWN_WORK_FIELDS) == {"ru_utime", "ru_stime"}


def test_the_spawn_work_tally_is_zeroed_by_the_door_that_declares_it():
    """Ключ ДВЕНАДЦАТОЙ оси берётся ОТТУДА ЖЕ, откуда обнуляется."""
    assert ticc.fresh_tally()["spawn_procs"] == []
    #: Два объявления одного набора суть ДВА ПРАВИЛА: выпади ключ из копии в
    #: `reset`, и непожатые порождения поползли бы НАРАСТАЮЩИМ итогом по
    #: соседним дверям (ровно так 29.12 поползли `names_exhausted`).
    #: ⚠️ Вопрос задаётся **AST**, а не счётом вхождений строки: первая
    #: редакция этой пробы выписала «ровно два» ИЗ ГОЛОВЫ при настоящих трёх и
    #: доложила о СВОЕЙ недостаче как о дефекте кода — дословно находка #1552
    #: про ожидаемый счёт аргументов. Утверждение пробы в том, что ключ
    #: объявлен РОВНО ОДНИМ СЛОВАРЁМ; сколько раз его ЧИТАЮТ — не её предмет.
    tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
    declared = [node for node in ast.walk(tree)
                if isinstance(node, ast.Dict)
                and any(isinstance(k, ast.Constant) and k.value == "spawn_procs"
                        for k in node.keys if k is not None)]
    assert len(declared) == 1, len(declared)


def test_a_spawn_work_subject_alone_yields_one_not_zero():
    """Код возврата спрашивает и ДВЕНАДЦАТУЮ ось: иначе находка дала бы 0."""
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_child_enum",
                        "records_kind": "no_child_enum",
                        "parses_kind": "no_parse", "volume_kind": "no_volume",
                        "read_volume_kind": "no_read_volume",
                        "name_volume_kind": "no_name_volume",
                        "record_volume_kind": "no_record_volume",
                        "spawn_work_kind": "child_work_dominates"}]}
    assert ticc.exit_code_for(report) == ticc.FOUND_EXIT


def test_an_unmeasured_spawn_work_alone_yields_two():
    report = {"outcome": "measured",
              "rows": [{"door": "d", "kind": "no_file_read",
                        "walk_kind": "no_walk", "names_kind": "no_walk",
                        "spawn_kind": "no_child_enum",
                        "records_kind": "no_child_enum",
                        "parses_kind": "no_parse", "volume_kind": "no_volume",
                        "read_volume_kind": "no_read_volume",
                        "name_volume_kind": "no_name_volume",
                        "record_volume_kind": "no_record_volume",
                        "spawn_work_kind": "unmeasured"}]}
    assert ticc.exit_code_for(report) == ticc.UNMEASURED_EXIT


def test_the_cpu_burning_child_is_told_apart_from_the_sleeping_one(tmp_path):
    """ВЫБОР ЕДИНИЦЫ ПРОВЕРЯЕМ: жгущий ребёнок дороже спящего.

    Это несущая проба оси. Прежние решения объявляли работу ребёнка
    неизмеримой, ссылаясь на то, что СТЕННЫЕ секунды работой не являются, — и
    ровно это сцена подтверждает с другой стороны: спящий ребёнок висит на
    стене дольше жгущего, а работы не несёт. Меряй ось стеной — и роли двух
    дверей ПЕРЕВЕРНУЛИСЬ бы.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    rows = _rows(got)
    burner = rows["enforce_delivery_lets_a_child_burn_the_cpu"]
    sleeper = rows["enforce_delivery_lets_a_child_sleep"]
    #: Обе двери породили РОВНО по одному ребёнку: по оси ПОРОЖДЕНИЯ они
    #: неразличимы, и различить их может ТОЛЬКО эта ось.
    assert burner["spawns"] == sleeper["spawns"] == 1, (burner, sleeper)
    assert burner["spawn_work_cpu"] > sleeper["spawn_work_cpu"], (
        burner["spawn_work_cpu"], sleeper["spawn_work_cpu"])
    #: А СТЕННЫЕ секунды у спящего БОЛЬШЕ: его ребёнок висит 0,35 с, тогда как
    #: жгущий укладывается заметно быстрее. Проба этого не измеряет (стена не
    #: воспроизводима на чужом хосте) — но именно ради этой перестановки
    #: единица и выбрана, и сцена её ДЕРЖИТ.
    assert sleeper["spawn_work_self"] > sleeper["spawn_work_cpu"], sleeper
    #: Обратная половина по НАБЛЮДЕНИЮ: спящий ребёнок не «ноль» — он
    #: ИЗМЕРЕН и мал. Утверждать «ровно ноль» значило бы привязаться к тому,
    #: сколько ЦПУ стоит старт интерпретатора на этом хосте.
    assert sleeper["spawn_work_cpu"] is not None
    assert sleeper["spawn_work_unreaped"] == 0, sleeper


def test_the_unreaped_rod_is_REACHABLE_on_a_real_door(tmp_path):
    """Род «НЕ ПОЖАТО» ДОСТИЖИМ на настоящей двери, а не только в сцене рода.

    Предмет на живых дверях доставки ПУСТ (замер 30.12: непожатых 0 из 13),
    и это делает контроль ОБЯЗАТЕЛЬНЫМ: без него ветка была бы недостижимой,
    а такие СНИМАЮТ, а не оставляют «на всякий случай» (урок M15, #1521).
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    rows = _rows(got)
    leaky = rows["enforce_delivery_leaves_a_child_unreaped"]
    assert leaky["spawns"] == 1, leaky
    assert leaky["spawn_work_unreaped"] == 1, leaky
    assert leaky["spawn_work_kind"] == "unmeasured", leaky
    assert "НЕ ПОЖАТО" in leaky["spawn_work_verdict_why"], leaky
    #: Обратная половина на НАСТОЯЩЕЙ двери: СЛЕДУЮЩАЯ по алфавиту дверь
    #: (`lets_a_child_burn_the_cpu` идёт сразу за `leaves_a_child_unreaped`)
    #: немотой НЕ заражается — ребёнок виновника УСПЕЛ отработать, и слив его
    #: взял. Без этой половины проба утверждала бы, что ось молчит ВСЕГДА, и
    #: ни одна мутация её бы не убила.
    burner = rows["enforce_delivery_lets_a_child_burn_the_cpu"]
    assert burner["spawn_work_unreaped"] == 0, burner
    assert burner["spawn_work_kind"] != "unmeasured", burner


def test_the_poison_reaches_the_HEIR_on_real_doors(tmp_path):
    """Непожатый ребёнок гасит ось и у СЛЕДУЮЩЕЙ двери, а не только у своей.

    Дверей в поддельном модуле больше одной, и порядок зова — порядок
    объявления: наследник непожатой двери обязан получить `unmeasured` с
    причиной ОБ ОТРАВЕ, а не свой чистый род.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    rows = got["rows"]
    names = [r["door"] for r in rows]
    culprit = names.index("enforce_delivery_lingers_an_unreaped_sleeper")
    #: Наследник выбран ПО СПИСКУ ПРИБОРА, а не по имени: утверждение пробы в
    #: том, что отрава достаётся СЛЕДУЮЩЕЙ двери, и назови её проба по имени —
    #: она зеленела бы, даже перестань отрава передаваться по порядку.
    assert culprit + 1 < len(rows), names
    heir = rows[culprit + 1]
    assert heir["door"] == "enforce_delivery_lingers_heir_does_nothing", heir["door"]
    assert heir["spawn_work_poisoned"] is True, heir
    assert heir["spawn_work_kind"] == "unmeasured", heir
    assert "ОТРАВЛЕНО" in heir["spawn_work_verdict_why"], heir
    #: Наследник НЕ ПОРОЖДАЛ ни одного ребёнка — значит без отравы он вышел бы
    #: ЗАМЕРОМ НУЛЯ, и именно его отрава и подменяет.
    assert heir["spawns"] == 0, heir
    #: Обратная половина: ВИНОВНИК отравленным НЕ помечен — отрава идёт
    #: ВПЕРЁД, и пометь она и его, причина у него подменилась бы с «НЕ ПОЖАТО»
    #: на «ОТРАВЛЕНО», то есть читатель не узнал бы, кто виноват.
    assert rows[culprit]["spawn_work_poisoned"] is False, rows[culprit]
    assert "НЕ ПОЖАТО" in rows[culprit]["spawn_work_verdict_why"], rows[culprit]


def test_the_twelfth_axis_tells_apart_what_the_eleven_call_IDENTICAL(tmp_path):
    """Доказательство, что ось ДВЕНАДЦАТАЯ, а не переименованная.

    Две двери сцены неразличимы для ВСЕХ ОДИННАДЦАТИ соседних осей: у каждой
    РОВНО одно порождение, обходов нет, чтений дерева нет, поток короткий, а
    разбор у обеих один и тот же. Единственное, чем они отличаются, — ГДЕ
    живёт работа: у одной в ЧУЖОМ процессе, у другой в СВОЁМ. Род им ставит
    только эта ось.

    ⚠️ Проба сверяет РОДЫ соседей на РАВЕНСТВО, а не на чистоту, и это
    НАМЕРЕННО: обе двери несут `volume_kind == "tree_volume"`, потому что
    САМ ПРИБОР разбирает переданную ребёнку программу
    (`foreign_spawn_observe` → `enumerating_calls_in` → `ast.parse`), и этот
    разбор ложится на ось РАЗБОРА СУДИМОЙ двери — замер 30.12:
    `parse_chars` вышел РОВНО длиной строки `-c` (34 и 29 символов). Это
    отдельная находка о приборе (`inbox-pribor-tseny-dverei-platit-na-osi-razbor`),
    и чинить её ПРИЦЕПОМ запрещено: прицепная починка ломает дифференциал
    (ADR-1278/1301). Равенство родов эту находку ОБХОДИТ, а не прячет: она
    бьёт по ОБЕИМ дверям одинаково.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    #: Половина НАГРУЗКИ работу ребёнка не уменьшает: дверь жжёт один и тот же
    #: цикл независимо от набора, поэтому постоянная часть ≈ полной.
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    rows = _rows(got)
    burner = rows["enforce_delivery_lets_a_child_burn_the_cpu"]
    worker = rows["enforce_delivery_lets_a_child_sleep"]
    eleven = ("kind", "walk_kind", "names_kind", "spawn_kind", "records_kind",
              "parses_kind", "volume_kind", "read_volume_kind",
              "name_volume_kind", "record_volume_kind")
    for key in eleven:
        assert burner[key] == worker[key], (key, burner[key], worker[key])
    assert burner["spawns"] == worker["spawns"] == 1, (burner, worker)
    #: А ДВЕНАДЦАТАЯ ось ставит им РАЗНЫЕ рода — в этом вся проба.
    assert burner["spawn_work_kind"] == "child_work_dominates", burner
    assert worker["spawn_work_kind"] == "spawn_work_small", worker
    assert ticc.exit_code_for(got) == ticc.FOUND_EXIT


def test_the_child_measurement_carries_the_spawn_work_axis_too(tmp_path):
    """Ключ ДВЕНАДЦАТОЙ оси доезжает из дочернего замера.

    Не доехал бы — половина была бы `None` у КАЖДОЙ двери, и ось объявляла бы
    «дифференциал НЕ СНЯТ» по вине самой меры, а не предмета.
    """
    root, pages = _fake_tree(tmp_path)
    counts, why = ticc._child_tree_counts(root, "fake_delivery.py", pages)
    assert counts is not None, why
    seen = counts["enforce_delivery_lets_a_child_burn_the_cpu"]
    assert "spawn_work_cpu" in seen, sorted(seen)
    assert seen["spawn_work_cpu"] is not None and seen["spawn_work_cpu"] > 0, seen
    #: Обратная половина: у двери БЕЗ порождений ключ приезжает ИЗМЕРЕННЫМ
    #: НУЛЁМ, а не пропадает — иначе «нулей нет» было бы неотличимо от
    #: «ключа нет».
    quiet = counts["enforce_delivery_silent"]
    assert quiet.get("spawn_work_cpu") == 0, quiet


def test_the_report_prints_BOTH_sides_of_the_child_work(tmp_path):
    """Порог печатается РЯДОМ с числом: без него «0,42 с» не значит ничего."""
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "payload_globs": [], "payload_files": len(pages),
                "threshold": len(pages)})
    text = ticc.render(got)
    assert "РАБОТА ДЕТЕЙ:" in text, text[:400]
    assert "НЕ ПОЖАТО" in text
    #: ⚠️ Спрашивается НЕ СЛОВО «своя», а ЧИСЛО ПОСЛЕ него: мутационный прогон
    #: #1553 нашёл ровно эту дыру — мутация, стёршая ЗНАЧЕНИЕ порога и
    #: оставившая слово, ВЫЖИЛА у первой редакции пробы. Читателю нужен порог,
    #: а не упоминание о нём.
    #: ⚠️ **Намеренная правка ADR-1369 (инв. #16), и она СУЖАЕТ ОТБОР, а не
    #: утверждение.** ПЯТНАДЦАТАЯ ось добавила ВТОРУЮ строку с тем же ярлыком —
    #: ПРИЧИНУ рода, и полей «своя N» у неё нет по построению. Отбери проба
    #: любую строку с ярлыком — её вердикт зависел бы от того, какой род выпал
    #: двери СЕГОДНЯ, а род ЭТОЙ оси и есть ровно то, что ADR-1369 признал
    #: невоспроизводимым. Утверждение прежнее: у КАЖДОЙ строки ДАННЫХ есть
    #: ЧИСЛО после слова «своя», и строк данных РОВНО столько, сколько дверей.
    sides = [ln for ln in text.splitlines() if "РАБОТА ДЕТЕЙ:" in ln
             and "(на половине" in ln]
    assert len(sides) == len(got["rows"]), (
        len(sides), len(got["rows"]),
        [ln for ln in text.splitlines() if "РАБОТА ДЕТЕЙ" in ln])
    for ln in sides:
        own = re.search(r"своя (\d+\.\d{4}|—) с", ln)
        assert own is not None, ln
    assert "итог по родам РАЗМЕРА ПОРОЖДЕНИЯ:" in text, [
        ln for ln in text.splitlines() if "итог по родам" in ln]
    #: ВЫБОР двери учёта и ИСКЛЮЧЁННОЕ поле ПЕЧАТАЮТСЯ: умолчание, о котором
    #: читатель не знает, есть выдумка под видом замера (урок ADR-1219).
    assert "дверь УЧЁТА РАБОТЫ РЕБЁНКА посчитана:" in text
    assert "ru_maxrss" in text
    assert "по оси РАЗМЕРА ПОРОЖДЕНИЯ" in text, [
        ln for ln in text.splitlines() if "ВИЛКА" in ln]


# --------------------------------------------------------------------------
# ЧЕТЫРНАДЦАТАЯ ось (ADR-1368) — СОБСТВЕННАЯ ПЛАТА ПРИБОРА
# --------------------------------------------------------------------------


def test_the_prober_work_guard_is_a_depth_and_not_a_flag():
    """Вложенные стоки: выход ВНУТРЕННЕГО не снимает объявление ВНЕШНЕГО.

    Положительный контроль НЕСУЩЕГО выбора. Стоки прибора ВЛОЖЕНЫ
    (`observe_out` зовёт и сток размера записи, и сток самих записей); сделай
    сторож флагом — и события внешнего стока, идущие ПОСЛЕ возврата
    внутреннего, приписались бы ДВЕРИ, то есть мера дала бы fail-OPEN ровно
    там, ради чего написана.
    """
    guard = ticc.ProberWorkGuard()
    assert not guard.active and guard.depth == 0
    with guard.claim():
        assert guard.active and guard.depth == 1
        with guard.claim():
            assert guard.depth == 2
        #: ВОТ ОНО: внутренний сток вышел, внешний ЕЩЁ ИДЁТ.
        assert guard.active, guard.depth
        assert guard.depth == 1
    #: ОБРАТНАЯ половина: по выходе из внешнего объявление СНЯТО — иначе
    #: сторож приписал бы прибору весь остаток прогона.
    assert not guard.active and guard.depth == 0


def test_the_guard_leaves_the_depth_as_it_found_it_when_the_sink_raises():
    """Сорвавшийся сток не приписывает прибору ВЕСЬ ОСТАТОК прогона.

    Возврат стои́т в ``finally``: состояние, пережившее сцену, есть дефект,
    даже когда зелено (`.claude/rules/deployment.md` § «СОСЕД ПО ПРОЦЕССУ»).
    """
    guard = ticc.ProberWorkGuard()
    with pytest.raises(RuntimeError):
        with guard.claim():
            raise RuntimeError("сток сорвался")
    assert guard.depth == 0 and not guard.active


def test_the_self_pay_verdict_tells_a_measured_zero_from_a_mute_one():
    """Три исхода ЧЕТЫРНАДЦАТОЙ оси различимы, и ноль есть ЗАМЕР (инв. #17).

    Сведи «приписано ноль» с «приписывать было нечем» — и немота выдавалась бы
    за замер; ровно это и отличает ADR-1368 от предшественников, где
    собственная плата на одиннадцати осях была НЕ ИЗМЕРЕНА, а читалась как
    ноль.
    """
    free, why = ticc.self_pay_verdict_for(0, {}, True, "ok")
    assert free == ticc.SELF_PAY_FREE and why == "", (free, why)

    found, why = ticc.self_pay_verdict_for(3, {"разбор": 2, "чтение": 1},
                                           True, "ok")
    assert found == ticc.SELF_PAY_FOUND, found
    assert "разбор×2" in why and "чтение×1" in why, why

    mute, why = ticc.self_pay_verdict_for(0, {}, False, "ok")
    assert mute == ticc.SELF_PAY_UNMEASURED, mute
    assert "НЕ СПРОШЕНА" in why, why

    #: Дверь, которая НЕ ОТРАБОТАЛА, о собственной плате не говорит ничего:
    #: событий её окна не случилось вовсе. Выдать это за `self_free` значило
    #: бы объявить замером нулём то, чего никто не мерил.
    silent, why = ticc.self_pay_verdict_for(0, {}, True, "raised")
    assert silent == ticc.SELF_PAY_UNMEASURED, silent
    assert "raised" in why, why


def test_the_axis_is_asked_at_EVERY_door_and_todays_answer_is_a_measured_zero(
        tmp_path):
    """Ось спрашивается у КАЖДОЙ двери, и сегодняшний ответ — НОЛЬ ЗАМЕРОМ.

    Это и есть число, ради которого ось написана: ADR-1346 и ADR-1367 закрыли
    собственную плату на ДВУХ осях из тринадцати, а на остальных одиннадцати
    она оставалась НЕ ИЗМЕРЕНА. Проба утверждает ОБЕ половины: ось СПРОШЕНА у
    всех дверей (``self_paid_asked``) И приписано ноль — «ответа нет» и «ответ
    ноль» обязаны быть различимы.
    """
    _got, rows, _root, _pages = _measured(tmp_path)
    assert rows, "ни одной двери — сцена не выражает свой предмет"
    free = 0
    for name, row in rows.items():
        assert row.get("self_paid_asked") is True, (name, row)
        assert row.get("self_paid", None) == 0, (name, row.get("self_paid"),
                                                 row.get("self_paid_sinks"))
        if row.get("state") == "ok":
            assert row.get("self_pay_kind") == ticc.SELF_PAY_FREE, (
                name, row.get("self_pay_kind"), row.get("self_pay_why"))
            free += 1
        else:
            #: ТРЕТИЙ ИСХОД И ЕГО ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: дверь, которая НЕ
            #: ОТРАБОТАЛА, о собственной плате не говорит ничего — событий её
            #: окна не случилось вовсе, и выдать это за ЗАМЕР НУЛЯ значило бы
            #: объявить нулём неизмеренное (инв. #17).
            assert row.get("self_pay_kind") == ticc.SELF_PAY_UNMEASURED, (
                name, row.get("state"), row.get("self_pay_kind"))
    assert free >= 10, free
    #: Предпосылка: сцена НЕСЁТ дверь, которая срывается, — иначе ветка
    #: третьего исхода выше НЕДОСТИЖИМА, и проба молчала бы о ней.
    assert any(r.get("state") != "ok" for r in rows.values()), sorted(
        (n, r.get("state")) for n, r in rows.items())


def _charged(root, pages, mod, monkeypatch, sink_work):
    """Замер ОДНОГО И ТОГО ЖЕ дерева, где СТОК прибора делает ``sink_work``.

    Форма ровно та, что у аварий ADR-1346/1367: сток, позванный подменённой
    дверью, сам задевает ДРУГУЮ подменённую дверь. Подменяется
    :func:`spawn_observe` — она и есть сток, который в обеих авариях платил, —
    а подлинник зовётся ДАЛЬШЕ, иначе сцена потеряла бы род порождения и
    покраснела бы о соседней оси.

    **Работа делается на КАЖДОМ порождении, а не на первом.** Счёт обнуляется
    ПЕРЕД каждой дверью, поэтому плата, сделанная однажды, легла бы на ту
    дверь, которая порождает ПЕРВОЙ, — а это не та дверь, о которой проба
    утверждает. Первая редакция помощника попалась ровно на этом.

    **Дерево у «до» и «после» ОДНО И ТО ЖЕ**: сравнивать числа двух РАЗНЫХ
    фальшивых деревьев значило бы приписать правке разницу самих деревьев.
    """
    real_observe = ticc.spawn_observe
    calls = []

    def paying(args, git_subcommand):
        calls.append(1)
        sink_work(root)
        return real_observe(args, git_subcommand)

    monkeypatch.setattr(ticc, "spawn_observe", paying)
    try:
        got = ticc.measure(root, "fake_delivery.py", pages, mod)
    finally:
        monkeypatch.undo()
    assert got["outcome"] == "measured", got.get("why")
    assert calls, "сток ни разу не позван — сцена не выражает свой предмет"
    return _rows(got)


def test_the_probers_own_read_is_charged_to_the_prober_not_to_the_door(
        tmp_path, monkeypatch):
    """Чтение, сделанное СТОКОМ, не ложится на ось ЧТЕНИЯ судимой двери.

    Положительный контроль формы ADR-1346: пока сток читал чужую программу
    счётным ``io.open``, КАЖДЫЙ спрошенный ребёнок прибавлял двери по чтению
    ВНЕ набора. Подлинная дверь (``os.open``) ту аварию закрыла, но закрыла
    РОВНО её; приписка закрывает КЛАСС — она спрашивает у стока, а не у
    догадки автора.
    """
    probe = tmp_path / "prober-own-read.txt"
    probe.write_text("щ" * 500, encoding="utf-8")

    def reads_through_the_counted_door(_root):
        #: Имя `io.open` разрешается В МОМЕНТ ЗОВА, то есть достаёт СЧЁТЧИК —
        #: иначе сцена читала бы подлинник и не выражала бы свой предмет.
        with io.open(probe, encoding="utf-8") as fh:
            fh.read()

    root, pages = _fake_tree(tmp_path)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    clean_rows = _charged(root, pages, mod, monkeypatch, lambda _r: None)
    rows = _charged(root, pages, mod, monkeypatch,
                    reads_through_the_counted_door)
    door = "enforce_delivery_asks_a_child_with_three_streams"
    assert rows[door]["self_paid"] >= 1, rows[door]
    assert rows[door]["self_paid_sinks"].get("чтение") == 1, rows[door]
    #: ОБРАТНАЯ половина: БЕЗ работы стока приписывать нечего, и ноль здесь
    #: есть ЗАМЕР. Без неё утверждение выше держалось бы на том, что ось
    #: приписывает что угодно.
    assert clean_rows[door]["self_paid"] == 0, clean_rows[door]
    #: НЕСУЩЕЕ: число ДВЕРИ не выросло ни на одно чтение и ни на один байт.
    #: ⚠️ Ключ СТРОКИ — `descriptors` (мн. ч.), а ключ СЧЁТА — `descriptor`:
    #: набрав второй, проба падает `KeyError`, а не утверждает о равенстве.
    for key in ("tree", "payload", "descriptors", "read_chars", "read_bytes"):
        assert rows[door][key] == clean_rows[door][key], (
            key, rows[door][key], clean_rows[door][key])


def test_the_probers_own_parse_is_charged_to_the_prober_not_to_the_door(
        tmp_path, monkeypatch):
    """Разбор, сделанный СТОКОМ, не ложится на ось РАЗБОРА судимой двери.

    Положительный контроль аварии ADR-1367, воспроизведённой дословно:
    ``_PRISTINE_COMPILE`` подменён поздним зовом ``builtins.compile``, то есть
    собственный разбор прибора снова идёт ЧЕРЕЗ СЧЁТНУЮ дверь. Тогда это дало
    постоянную добавку в ДВА разбора на КАЖДЫЙ прогон и СМЕНИЛО РОД вердикта
    у двух дверей (`parse_small` → `parse_scaled`) — то есть ошибка шла в
    сторону «ДЁШЕВО», а не только «много».
    """
    monkeypatch.setattr(ticc, "_PRISTINE_COMPILE",
                        lambda *a, **k: builtins.compile(*a, **k))
    root, pages = _fake_tree(tmp_path)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    rows = _rows(got)
    door = "enforce_delivery_asks_a_child_with_three_streams"
    assert rows[door]["self_paid_sinks"].get("разбор", 0) >= 1, rows[door]

    #: ОБРАТНАЯ половина — ПОДЛИННАЯ дверь на месте: приписывать нечего, и
    #: ноль здесь есть ЗАМЕР. Без неё утверждение выше держалось бы на том,
    #: что ось приписывает что угодно.
    monkeypatch.undo()
    clean = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert clean["outcome"] == "measured", clean.get("why")
    clean_rows = _rows(clean)
    assert clean_rows[door]["self_paid"] == 0, clean_rows[door]
    #: И число ДВЕРИ от приписки НЕ ПОСТРАДАЛО: ось разбора у обоих замеров
    #: одна и та же, то есть приписка ВЫЧЛА собственную плату, а не прибавила
    #: её под другим именем.
    assert rows[door]["parses"] == clean_rows[door]["parses"], (
        rows[door]["parses"], clean_rows[door]["parses"])
    assert rows[door]["parse_chars"] == clean_rows[door]["parse_chars"], (
        rows[door]["parse_chars"], clean_rows[door]["parse_chars"])


def test_the_probers_own_child_is_charged_once_and_is_never_reaped(
        tmp_path, monkeypatch):
    """Ребёнок, порождённый СТОКОМ, приписан ОДИН раз и в пожимаемые не попал.

    Две находки одной сценой. Первая: сумма приписки обязана сходиться с её
    разбивкой — посчитай одно порождение И в стоке порождения, И в стоке
    родословной, и мера повторила бы дефект `run`/`Popen` (#1517), где от
    двойного счёта все числа вышли вдвое. Вторая: чужой ребёнок не вправе
    попасть в перечень ПОЖИМАЕМЫХ — ДВЕНАДЦАТАЯ ось спрашивает у каждого
    ``returncode``, и ребёнок прибора отравил бы дельту двери.
    """
    #: Ребёнка ДВА, и второй НЕ ПОЖАТ — это РАЗЛИЧАЮЩАЯ сцена, без которой
    #: мутация «ребёнок прибора попал в перечень пожимаемых» ВЫЖИВАЕТ (замер
    #: #1555: пожатый `subprocess.run` оставляет `returncode` выставленным, и
    #: «не пожато 0» выходит ОДИНАКОВО с гейтом и без него). Непожатого
    #: ПОЖИМАЕТ САМА ПРОБА, после замера, — иначе она оставила бы зомби.
    left = []

    def spawns_a_child_of_its_own(_root):
        subprocess.run([sys.executable, "-c", "pass"], capture_output=True)
        left.append(subprocess.Popen([sys.executable, "-c", "pass"],
                                     stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL))

    root, pages = _fake_tree(tmp_path)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    clean_rows = _charged(root, pages, mod, monkeypatch, lambda _r: None)
    try:
        rows = _charged(root, pages, mod, monkeypatch,
                        spawns_a_child_of_its_own)
    finally:
        for proc in left:
            proc.wait()
    assert left, "непожатый ребёнок не порождён — сцена не различает M12"
    door = "enforce_delivery_asks_a_child_with_three_streams"
    row = rows[door]
    assert row["self_paid_sinks"].get("порождение") == 2, row
    #: СУММА СХОДИТСЯ С РАЗБИВКОЙ — ни одно событие не посчитано дважды.
    assert row["self_paid"] == sum(row["self_paid_sinks"].values()), row
    #: Ребёнок прибора прошёл И через дверь ВЫВОДА: стоки ЗАПИСЕЙ и РАЗМЕРА
    #: ЗАПИСИ приписаны ему же, и числа этих осей у двери НЕ ВЫРОСЛИ. Без
    #: этих двух утверждений гейты обоих стоков не убивала бы ни одна
    #: мутация, то есть стояли бы «на всякий случай».
    assert row["self_paid_sinks"].get("записи", 0) >= 1, row
    assert row["self_paid_sinks"].get("размер записи", 0) >= 1, row
    for key in ("child_records", "records_unseen", "record_observed",
                "record_chars", "record_bytes", "record_sides"):
        assert row[key] == clean_rows[door][key], (
            key, row[key], clean_rows[door][key])
    #: Число ПОРОЖДЕНИЙ двери не выросло, и непожатых у неё по-прежнему нет.
    assert row["spawns"] == clean_rows[door]["spawns"], (
        row["spawns"], clean_rows[door]["spawns"])
    #: НЕСУЩЕЕ (убийца M12): непожатый ребёнок ПРИБОРА в перечень ДВЕНАДЦАТОЙ
    #: оси не попал — попади он туда, дверь получила бы чужое «не пожато 1» и
    #: ОТРАВИЛА БЫ дельту наследника.
    assert row["spawn_work_unreaped"] == 0, row
    assert row["spawn_work_poisoned"] is False, row


def test_the_probers_own_enumeration_is_charged_to_the_prober_not_the_door(
        tmp_path, monkeypatch):
    """Перечисление и ИМЕНА, добытые СТОКОМ, не ложатся на оси судимой двери.

    Заказ G1319 п. 1 назвал ОБХОД и ИМЕНА кандидатами класса по построению:
    `walk_names` спрашивает имена у ЧУЖОГО итератора, то есть сток ПОЛУЧАЕТ их
    сам. Сцена воспроизводит эту форму — сток перечисляет каталог СЧЁТНОЙ
    дверью, — и без неё гейты обоих стоков не убивала бы ни одна мутация.
    """
    def lists_a_directory(root):
        #: Имя `os.listdir` разрешается В МОМЕНТ ЗОВА, то есть достаёт
        #: СЧЁТЧИК: подмена стои́т на `os`, а не на локальной ссылке.
        os.listdir(str(root / "vocab"))

    root, pages = _fake_tree(tmp_path)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    clean_rows = _charged(root, pages, mod, monkeypatch, lambda _r: None)
    rows = _charged(root, pages, mod, monkeypatch, lists_a_directory)
    door = "enforce_delivery_asks_a_child_with_three_streams"
    row = rows[door]
    assert row["self_paid_sinks"].get("обход") == 1, row
    #: ИМЕНА — ОТДЕЛЬНЫЙ сток и отдельное утверждение: обёртка перечисления
    #: ставится у КАЖДОГО обхода, и имена приходят ПОЗЖЕ самого зова.
    assert row["self_paid_sinks"].get("имена", 0) >= 1, row
    #: НЕСУЩЕЕ: ни одна ось двери не выросла — ни счёт обходов, ни счёт имён,
    #: ни объём имён.
    for key in ("walks", "walk_names", "name_chars", "name_bytes",
                "names_exhausted", "names_abandoned"):
        assert row[key] == clean_rows[door][key], (
            key, row[key], clean_rows[door][key])
    #: ОБРАТНАЯ половина: БЕЗ работы стока приписывать нечего.
    assert clean_rows[door]["self_paid"] == 0, clean_rows[door]


def test_the_sealed_path_carries_the_axis_too(tmp_path):
    """Вердикт оси ставится И на ЗАПЕЧАТАННОМ пути, а не только с дифференциалом.

    Мест, ставящих род, ДВА: `apply_differential` и `seal_rows_without_differential`
    (дочерний режим и прогон без второй нагрузки). Поставь род только в первом —
    и у дочернего замера ось пропала бы МОЛЧА, то есть «плата не спрошена»
    читалось бы как «её нет». Ось собственной платы половинной нагрузки НЕ
    ИМЕЕТ, поэтому на запечатанном пути она обязана быть ПОЛНОЦЕННОЙ, а не
    `unmeasured`: запечатывают НЕИЗМЕРЕННУЮ пропорцию, а не приписку.
    """
    root, pages = _fake_tree(tmp_path)
    mod, why = ticc._neighbour(_ROOT / "scripts")
    assert mod is not None, why
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    assert got["outcome"] == "measured", got.get("why")
    ticc.seal_rows_without_differential(got, threshold=8, pages_full=len(pages))
    rows = _rows(got)
    free = 0
    for name, row in rows.items():
        assert "self_pay_kind" in row, (name, sorted(row))
        if row.get("state") == "ok":
            assert row["self_pay_kind"] == ticc.SELF_PAY_FREE, (
                name, row["self_pay_kind"], row.get("self_pay_why"))
            free += 1
    assert free >= 10, free


def test_every_declared_sink_is_charged_somewhere_and_every_charge_declared():
    """Объявленный перечень стоков СВЕРЯЕТСЯ С КОДОМ, а не с памятью автора.

    Объявление, у которого нет зова, есть украшение: читатель прочтёт «ось
    спрашивает у восьми стоков» там, где спрашивает у шести. Зов, которого нет
    в объявлении, — та же беда с другой стороны: отчёт напечатает перечень, в
    котором найденного стока НЕТ. Меряется AST: совпадение по подстроке нашло
    бы имя стока в ДОКСТРИНГЕ (дословная находка #1217).
    """
    tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
    charged = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call)
                and getattr(node.func, "id", "") == "charge_self"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)):
            charged.add(node.args[0].value)
    declared = set(ticc.SELF_PAY_SINKS)
    assert charged == declared, (sorted(declared - charged),
                                 sorted(charged - declared))
    #: Предпосылка сцены: зовы НАЙДЕНЫ. Пустое множество иначе совпало бы с
    #: пустым объявлением, и проба молчала бы от своего же дефекта.
    assert len(charged) == 7, sorted(charged)
    #: И ось, у которой приписки НЕТ, названа вслух — иначе «её тут нет»
    #: читалось бы как «собственной платы на ней ноль» (инв. #17).
    assert "размер ЧТЕНИЯ" in ticc.SELF_PAY_DOORLESS_AXIS
    assert "размер порождения" in ticc.SELF_PAY_DOORLESS_AXIS


def test_the_report_prints_the_measured_zero_and_the_declared_sinks(tmp_path):
    """Печать называет И ЗАМЕР НУЛЯ, И то, о ЧЁМ он: перечень стоков.

    Без перечня «плата прибора ноль» прочиталось бы как «ноль по всем
    тринадцати осям», тогда как приписка спрашивается у ВОСЬМИ стоков, а у
    ДВЕНАДЦАТОЙ оси подменённой двери нет вовсе (урок ADR-1219: охват обязан
    быть НАЗВАН, иначе читатель получает выдумку под видом замера).
    """
    got, _rows_, root, pages = _measured(tmp_path)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "payload_globs": [], "payload_files": len(pages),
                "threshold": len(pages)})
    text = ticc.render(got)
    assert "итог по родам ПЛАТЫ ПРИБОРА" in text, text[-800:]
    assert "ПЛАТА ПРИБОРА: 0 событ" in text, [
        ln for ln in text.splitlines() if "ПЛАТА ПРИБОРА" in ln][:3]
    assert "собственная плата прибора ИЗМЕРЕНА и равна НУЛЮ" in text, [
        ln for ln in text.splitlines() if "ПРИБОР" in ln][:5]
    for sink in ticc.SELF_PAY_SINKS:
        assert sink in text, sink
    assert "вне приписки:" in text and "ADR-1366" in text, [
        ln for ln in text.splitlines() if "вне приписки" in ln]


# ─────────────────────────────────────────────────────────────────────────────
# ПЯТНАДЦАТАЯ ось (ADR-1369) — ВОСПРОИЗВОДИМОСТЬ вердикта ДВЕНАДЦАТОЙ.
#
# Числа сцен — ЖИВОЙ ЗАМЕР контрольной пары #1556 (два свежих дерева ОДНОЙ
# вершины `9461edf37`, 66 страниц, `__pycache__` = 0 у обоих), дверь
# `enforce_delivery_parses_under_declared_python`. Выдуманных чисел здесь нет
# ни одного: на этой двери род и переехал `child_work_dominates` →
# `spawn_work_small` БЕЗ единого изменённого байта.
# ─────────────────────────────────────────────────────────────────────────────

#: ЗАМЕР дерева A (где род вышел НАХОДКОЙ) и дерева B (где той же находки нет).
_PAIR_PAGES = (66, 34)
_PAIR_A = {"cpu": 0.08524, "half": 0.081541, "self": 0.038739}
_PAIR_B = {"cpu": 0.094487, "half": 0.054678, "self": 0.03389}


def _noise_of_the_measured_pair():
    """Шум ЖИВОЙ пары одной дверью. Одно объявление на все сцены ниже."""
    return ticc.spawn_work_noise_for(
        _PAIR_A["cpu"], _PAIR_A["half"], _PAIR_B["cpu"], _PAIR_B["half"],
        _PAIR_A["self"], _PAIR_B["self"], *_PAIR_PAGES)


def test_the_measured_pair_flips_the_verdict_and_the_noise_catches_it():
    """Главная проба оси: НАХОДКА, которой нет на соседнем хосте, НЕ находка.

    Без ADR-1369 прибор печатал на дереве A род `child_work_dominates`, на
    дереве B — `spawn_work_small`, и оба раза УВЕРЕННО. Теперь разница сторон
    сверяется с ИЗМЕРЕННЫМ шумом, и род честно говорит «ответил бы о хосте».
    """
    noise, kind, why = _noise_of_the_measured_pair()
    assert kind == ticc.SPAWN_WORK_NOISE_MEASURED, (kind, why)
    fixed = ticc.fixed_component(_PAIR_A["cpu"], _PAIR_A["half"], *_PAIR_PAGES)
    gap = abs(fixed - _PAIR_A["self"])
    #: Предмет пробы — именно ОТНОШЕНИЕ: шум БОЛЬШЕ разницы, ради которой
    #: прибор звал дверь находкой. Утверждать «шум > 0» было бы тавтологией.
    assert noise > gap, (noise, gap)
    verdict, reason = ticc.spawn_work_verdict_for(
        _PAIR_A["cpu"], _PAIR_A["self"], 0, 2, _PAIR_A["half"], *_PAIR_PAGES,
        "ok", True, (), False, None, noise, kind, why)
    assert verdict == ticc.SPAWN_WORK_NOISE_BOUND, (verdict, reason)
    assert "НЕ ПРЕВЫШАЕТ" in reason and "ХОСТЕ" in reason, reason

    #: ОБРАТНАЯ ПОЛОВИНА — тот же замер при повторе БЕЗ СЪЕЗДА: род остаётся
    #: НАХОДКОЙ. Без неё проба утверждала бы «ось молчит всегда», то есть
    #: подтверждала бы ослабление вместо починки (инв. #16).
    quiet, quiet_kind, quiet_why = ticc.spawn_work_noise_for(
        _PAIR_A["cpu"], _PAIR_A["half"], _PAIR_A["cpu"], _PAIR_A["half"],
        _PAIR_A["self"], _PAIR_A["self"], *_PAIR_PAGES)
    assert (quiet, quiet_kind) == (0.0, ticc.SPAWN_WORK_NOISE_MEASURED), (
        quiet, quiet_kind, quiet_why)
    still, still_why = ticc.spawn_work_verdict_for(
        _PAIR_A["cpu"], _PAIR_A["self"], 0, 2, _PAIR_A["half"], *_PAIR_PAGES,
        "ok", True, (), False, None, quiet, quiet_kind, quiet_why)
    assert still == "child_work_dominates", (still, still_why)


def test_a_repeat_of_the_FULL_load_alone_would_not_have_caught_it():
    """Повтор ОДНОЙ полной нагрузки шум НЕ ЛОВИТ — и это ИЗМЕРЕНО.

    Первая редакция двери повторяла только полную нагрузку. На живых числах
    пары она даёт шум МЕНЬШЕ разницы сторон, то есть род остался бы находкой:
    господствующий источник съезда — ПОЛОВИННЫЙ замер, входящий в постоянную
    часть с коэффициентом ``pages_full / (pages_full - pages_half)``.

    Проба стои́т здесь затем, чтобы «повторять обе» не выглядело вкусовщиной:
    сними вторую половину повтора — и эта проба покраснеет ЧИСЛОМ.
    """
    pf, ph = _PAIR_PAGES
    fixed = ticc.fixed_component(_PAIR_A["cpu"], _PAIR_A["half"], pf, ph)
    gap = abs(fixed - _PAIR_A["self"])
    #: Шум, какой дала бы мера, повторившая ТОЛЬКО полную нагрузку.
    half_blind = abs(ticc.fixed_component(_PAIR_B["cpu"], _PAIR_A["half"],
                                          pf, ph) - fixed) \
        + abs(_PAIR_B["self"] - _PAIR_A["self"])
    assert half_blind < gap, (half_blind, gap)
    #: А мера, повторяющая ОБЕ, — ловит.
    both, _kind, _why = _noise_of_the_measured_pair()
    assert both > gap, (both, gap)


def test_the_noise_door_SUMS_both_sides_and_a_maximum_would_not():
    """Стороны шумят НЕЗАВИСИМО: максимум назвал бы воспроизводимым съезд.

    Сцена РАЗЛИЧАЮЩАЯ намеренно: у обеих сторон съезд НЕНУЛЕВОЙ и РАЗНЫЙ,
    поэтому сумма и максимум дают разные числа. Совпади они — мутация «брать
    максимум» выжила бы, не отличаясь от верного кода (урок #1555, M12).
    """
    pf, ph = 66, 34
    noise, kind, why = ticc.spawn_work_noise_for(
        0.10, 0.08, 0.12, 0.08, 0.05, 0.09, pf, ph)
    assert kind == ticc.SPAWN_WORK_NOISE_MEASURED, (kind, why)
    drift_fixed = abs(ticc.fixed_component(0.12, 0.08, pf, ph)
                      - ticc.fixed_component(0.10, 0.08, pf, ph))
    drift_bar = abs(0.09 - 0.05)
    assert drift_fixed > 0 and drift_bar > 0, (drift_fixed, drift_bar)
    assert drift_fixed != drift_bar, (drift_fixed, drift_bar)
    assert noise == round(drift_fixed + drift_bar, 6), (noise, drift_fixed,
                                                        drift_bar)
    assert noise > max(drift_fixed, drift_bar), noise


def test_a_bar_named_by_INPUT_carries_zero_noise_by_measurement():
    """Порог-ВХОД замером не является — шума у него РОВНО ноль, и это ЗАМЕР.

    Обратная половина обязательна: без неё мутация «шум порога всегда ноль»
    выжила бы, ведь в названной сцене он и так ноль.
    """
    pf, ph = 66, 34
    named, kind, _why = ticc.spawn_work_noise_for(
        0.10, 0.08, 0.12, 0.08, 0.05, 0.09, pf, ph, limit=0.02)
    assert kind == ticc.SPAWN_WORK_NOISE_MEASURED, kind
    drift_fixed = abs(ticc.fixed_component(0.12, 0.08, pf, ph)
                      - ticc.fixed_component(0.10, 0.08, pf, ph))
    assert named == round(drift_fixed, 6), (named, drift_fixed)
    #: ОБРАТНАЯ ПОЛОВИНА — тот же замер БЕЗ названного входа: съезд
    #: собственной работы двери в шум ВХОДИТ.
    measured, _k2, _w2 = ticc.spawn_work_noise_for(
        0.10, 0.08, 0.12, 0.08, 0.05, 0.09, pf, ph)
    assert measured > named, (measured, named)


def test_the_noise_names_WHICH_repeat_is_missing_and_they_differ():
    """«Не спрашивал» · «нет полной» · «нет половины» — ТРИ разных причины.

    Склей их — и читатель отчёта не узнал бы, снимать ли ему вход или чинить
    дочерний замер (инв. #17: исходы обязаны быть РАЗЛИЧИМЫ, а не просто
    ненулевые).
    """
    pf, ph = 66, 34
    none_asked = ticc.spawn_work_noise_for(0.1, 0.08, None, None, 0.05, None,
                                           pf, ph, asked=False)
    no_full = ticc.spawn_work_noise_for(0.1, 0.08, None, 0.08, 0.05, 0.05,
                                        pf, ph, why="ребёнок не отдал JSON")
    no_half = ticc.spawn_work_noise_for(0.1, 0.08, 0.1, None, 0.05, 0.05,
                                        pf, ph)
    both_gone = ticc.spawn_work_noise_for(0.1, 0.08, None, None, 0.05, 0.05,
                                          pf, ph)
    for value, kind, _why in (none_asked, no_full, no_half, both_gone):
        assert value is None, value
        assert kind == ticc.SPAWN_WORK_NOISE_UNMEASURED, kind
    assert "НЕ СПРОШЕН" in none_asked[2], none_asked[2]
    assert "ПОЛНОЙ" in no_full[2] and "JSON" in no_full[2], no_full[2]
    assert "ПОЛОВИННОЙ" in no_half[2], no_half[2]
    assert "целиком" in both_gone[2], both_gone[2]
    #: Четыре причины РАЗЛИЧНЫ между собой — иначе они и были бы одной.
    assert len({none_asked[2], no_full[2], no_half[2], both_gone[2]}) == 4


def test_the_own_side_missing_in_the_repeat_is_unmeasured_not_zero():
    """Собственная работа, не ответившая во втором замере, — НЕ нулевой шум."""
    pf, ph = 66, 34
    value, kind, why = ticc.spawn_work_noise_for(0.1, 0.08, 0.1, 0.08, 0.05,
                                                 None, pf, ph)
    assert value is None and kind == ticc.SPAWN_WORK_NOISE_UNMEASURED, (value,
                                                                        kind)
    assert "ПОРОГА" in why, why
    #: ОБРАТНАЯ ПОЛОВИНА: та же пропажа при НАЗВАННОМ входе шума не гасит —
    #: порога-замера там нет вовсе, и спрашивать о нём нечего.
    named, named_kind, _ = ticc.spawn_work_noise_for(0.1, 0.08, 0.1, 0.08,
                                                     0.05, None, pf, ph,
                                                     limit=0.02)
    assert named_kind == ticc.SPAWN_WORK_NOISE_MEASURED, named_kind
    assert named == 0.0, named


def test_an_unmeasured_noise_mutes_the_twelfth_axis_with_a_named_reason():
    """Шум НЕ ИЗМЕРЕН ⇒ род НЕ ИЗМЕРЕНО, а не «шума ноль» (инв. #17)."""
    kind, why = ticc.spawn_work_verdict_for(
        _PAIR_A["cpu"], _PAIR_A["self"], 0, 2, _PAIR_A["half"], *_PAIR_PAGES,
        "ok", True, (), False, None, None,
        ticc.SPAWN_WORK_NOISE_UNMEASURED, "повтор НЕ СНЯТ целиком")
    assert kind == "unmeasured", kind
    assert "НЕ СНЯТ" in why, why
    #: Причина НЕ выдумывается, когда её принесли: дверь шума уже объяснила,
    #: чего не хватило, и вердикт обязан донести ЕЁ слова, а не свои.
    bare, bare_why = ticc.spawn_work_verdict_for(
        _PAIR_A["cpu"], _PAIR_A["self"], 0, 2, _PAIR_A["half"], *_PAIR_PAGES,
        "ok", True, (), False, None)
    assert bare == "unmeasured", bare
    assert "шум величины НЕ ИЗМЕРЕН" in bare_why, bare_why
    #: ОБРАТНАЯ ПОЛОВИНА: тот же замер с ИЗМЕРЕННЫМ шумом род ставит.
    ok_kind, _ = ticc.spawn_work_verdict_for(
        _PAIR_A["cpu"], _PAIR_A["self"], 0, 2, _PAIR_A["half"], *_PAIR_PAGES,
        "ok", True, (), False, None, 0.0, ticc.SPAWN_WORK_NOISE_MEASURED, "")
    assert ok_kind == "child_work_dominates", ok_kind


def test_the_noise_question_stands_BEFORE_the_rod_not_beside_it():
    """Порядок несущий: род, вынесенный до вопроса о шуме, и есть предмет.

    Сцена подаёт НАХОДКУ (постоянная часть выше порога) при НЕИЗМЕРЕННОМ шуме:
    пропусти дверь вопрос о шуме вперёд — и прибор назвал бы предметом то, о
    чём не знает, воспроизводим ли его вердикт.
    """
    kind, _why = ticc.spawn_work_verdict_for(
        0.9, 0.01, 0, 2, 0.9, 8, 4, "ok", True, (), False, None, None,
        ticc.SPAWN_WORK_NOISE_UNMEASURED, "")
    assert kind == "unmeasured", kind
    #: А отсев НЕ ИЗМЕРЕНО по НЕПОЖАТОМУ ребёнку стои́т ВЫШЕ шума: там ось
    #: молчит по своей причине, и подменять её причиной шума нельзя.
    leaky, leaky_why = ticc.spawn_work_verdict_for(
        0.9, 0.01, 1, 2, 0.9, 8, 4, "ok", True, (), False, None, None,
        ticc.SPAWN_WORK_NOISE_UNMEASURED, "")
    assert leaky == "unmeasured" and "НЕ ПОЖАТО" in leaky_why, leaky_why


def test_the_noise_bound_kind_goes_to_the_UNMEASURED_exit_code():
    """Разница в шуме — вопрос БЕЗ ответа, и код обязан это сказать.

    Выдай его за 0 — прибор объявил бы ЗАМЕРОМ НУЛЯ ось, на которую не
    ответил; выдай за 1 — назвал бы предметом то, чего не измерил.
    """
    clean = {"door": "d", "kind": "no_file_read", "walk_kind": "no_walk",
             "names_kind": "no_walk", "spawn_kind": "no_spawn",
             "records_kind": "no_records", "parses_kind": "no_parse",
             "volume_kind": "no_volume", "read_volume_kind": "no_read_volume",
             "name_volume_kind": "no_name_volume",
             "record_volume_kind": "no_record_volume",
             "spawn_work_kind": "no_spawn_work"}
    assert ticc.exit_code_for({"outcome": "measured",
                               "rows": [dict(clean)]}) == ticc.CLEAN_EXIT
    noisy = dict(clean, spawn_work_kind=ticc.SPAWN_WORK_NOISE_BOUND)
    assert ticc.exit_code_for({"outcome": "measured",
                               "rows": [noisy]}) == ticc.UNMEASURED_EXIT
    #: И находка РЯДОМ с ним даёт 1 со сказанной нижней границей, а не 2.
    found = dict(clean, spawn_work_kind="child_work_dominates")
    assert ticc.exit_code_for({"outcome": "measured",
                               "rows": [noisy, found]}) == ticc.FOUND_EXIT


def test_BOTH_verdict_sites_ask_the_noise_door():
    """Площадок вердикта ДВЕ, и ось обязана быть у ОБЕИХ (урок #1555, M13).

    Проводка меряется **AST**: совпадение подстроки зачло бы упоминание имени
    в докстринге или в комментарии за зов.
    """
    tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
    sites = {node.name: node for node in ast.walk(tree)
             if isinstance(node, ast.FunctionDef)
             and node.name in ("apply_differential",
                               "seal_rows_without_differential")}
    assert sorted(sites) == ["apply_differential",
                             "seal_rows_without_differential"], sorted(sites)
    for name, node in sites.items():
        called = {c.func.id for c in ast.walk(node)
                  if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
        assert "spawn_work_noise_for" in called, (name, sorted(called))
        assert "spawn_work_verdict_for" in called, (name, sorted(called))


def test_the_repeat_runs_the_SAME_loads_not_a_third_one(tmp_path, monkeypatch):
    """Повтор берёт ТЕ ЖЕ нагрузки: иначе разница была бы сигналом, не шумом.

    Сцена перехватывает ЕДИНСТВЕННУЮ дверь дочернего замера и записывает, с
    какими наборами её звали. Мутация, подавшая повтору третий набор (или
    половину вместо полной), краснеет ЧИСЛОМ страниц, а не словом.
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    seen: list = []
    real = ticc._child_tree_counts

    def _spy(root_, module_rel, paths, *a, **kw):
        seen.append(list(paths))
        return real(root_, module_rel, paths, *a, **kw)

    monkeypatch.setattr(ticc, "_child_tree_counts", _spy)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    assert len(seen) == 3, [len(s) for s in seen]
    half = ticc.half_payload(pages)
    assert seen[0] == half, (len(seen[0]), len(half))
    #: ПОВТОР ПОЛНОЙ — РОВНО исходный набор, а не «побольше половины».
    assert seen[1] == list(pages), (len(seen[1]), len(pages))
    #: ПОВТОР ПОЛОВИНЫ — РОВНО та же половина, что в первом замере.
    assert seen[2] == half, (len(seen[2]), len(half))
    assert (got["spawn_work_repeat"]["taken"]
            and got["spawn_work_repeat"]["taken_full"]
            and got["spawn_work_repeat"]["taken_half"]), got["spawn_work_repeat"]


def test_the_child_measurement_carries_the_OWN_work_too(tmp_path):
    """Шум ПОРОГА нельзя снять, не получив второго замера СВОЕЙ работы.

    Не доехал бы ключ — дверь шума объявляла бы НЕ ИЗМЕРЕНО у КАЖДОЙ двери, и
    ось молчала бы по вине самой меры, а не предмета.
    """
    root, pages = _fake_tree(tmp_path)
    counts, why = ticc._child_tree_counts(root, "fake_delivery.py", pages)
    assert counts is not None, why
    seen = counts["enforce_delivery_lets_a_child_burn_the_cpu"]
    assert "spawn_work_self" in seen, sorted(seen)
    assert seen["spawn_work_self"] is not None, seen
    #: ОБРАТНАЯ ПОЛОВИНА: у молчащей двери ключ приезжает ЧИСЛОМ, а не
    #: пропадает — иначе «нулей нет» было бы неотличимо от «ключа нет».
    quiet = counts["enforce_delivery_silent"]
    assert quiet.get("spawn_work_self") is not None, quiet


def test_the_axis_is_muted_with_a_named_reason_when_the_input_removes_it(
        tmp_path):
    """Снятый вход ПЕЧАТАЕТСЯ и гасит ось СВОЕЙ причиной, а не нулём.

    Это и есть рычаг, которым проба чужой оси снимает предмет ЭТОЙ, — но
    снятый молча он читался бы как «шума нет».
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8,
                            work_repeat=False)
    rows = _rows(got)
    burner = rows["enforce_delivery_lets_a_child_burn_the_cpu"]
    assert burner["spawn_work_noise"] is None, burner["spawn_work_noise"]
    assert burner["spawn_work_noise_kind"] == ticc.SPAWN_WORK_NOISE_UNMEASURED
    assert burner["spawn_work_kind"] == "unmeasured", burner
    assert "НЕ СПРОШЕН" in burner["spawn_work_verdict_why"], burner
    assert got["spawn_work_repeat"]["asked"] is False, got["spawn_work_repeat"]


def test_the_noise_and_the_choice_of_the_repeat_are_BOTH_printed(tmp_path):
    """Шум печатается У КАЖДОЙ двери, а выбор повтора — в шапке.

    «Шум измерен и равен нулю» есть ЗАМЕР, и молчание о нём сделало бы его
    неотличимым от «повтор не снят» (инв. #17).
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    got.update({"repo_root": str(root), "delivery_module": "fake_delivery.py",
                "payload_globs": [], "payload_files": len(pages),
                "threshold": len(pages)})
    text = ticc.render(got)
    #: ⚠️ Спрашивается ЧИСЛО после слова, а не слово: мутация, стёршая
    #: значение и оставившая ярлык, пережила бы проверку на подстроку
    #: (дословно находка #1553 о пороге РАБОТЫ ДЕТЕЙ).
    lines = [ln for ln in text.splitlines() if "ШУМ ВЕЛИЧИНЫ:" in ln
             and "повтор полной" in ln]
    assert lines, [ln for ln in text.splitlines() if "ШУМ" in ln]
    #: ⚠️ И ЧИСЛО после ярлыка — не только ярлык. Первая редакция спрашивала
    #: подстроку, и мутация, стёршая ЗНАЧЕНИЕ повтора и оставившая слова,
    #: ПЕРЕЖИЛА БЫ её (дословно находка #1553 о пороге РАБОТЫ ДЕТЕЙ).
    import re as _re
    with_numbers = [ln for ln in lines
                    if _re.search(r"повтор полной (—|\d+\.\d{4})", ln)
                    and _re.search(r"повтор половины (—|\d+\.\d{4})", ln)]
    assert with_numbers == lines, [ln for ln in lines
                                   if ln not in with_numbers]
    assert any("повторный замер ТЕХ ЖЕ нагрузок" in ln
               for ln in text.splitlines()), [ln for ln in text.splitlines()
                                              if "повторный" in ln]


def test_the_HALF_repeat_failing_alone_is_named_and_does_not_pass_for_taken(
        tmp_path, monkeypatch):
    """«Снят у полной» и «снят у обеих» — РАЗНЫЕ утверждения (инв. #17).

    Сцена РАЗЛИЧАЮЩАЯ: полный повтор удаётся, ПОЛОВИННЫЙ — нет. Без неё
    мутация, объявляющая повтор снятым по ОДНОЙ стороне, выжила бы: в обычном
    прогоне обе стороны снимаются вместе, и флаги совпадают (урок #1555, M12 —
    мутация без различающей сцены выживает).
    """
    root, pages = _fake_tree(tmp_path)
    mod, _why = ticc._neighbour(_ROOT / "scripts")
    got = ticc.measure(root, "fake_delivery.py", pages, mod)
    real = ticc._child_tree_counts
    calls = {"n": 0}

    def _flaky(*a, **kw):
        calls["n"] += 1
        #: ТРЕТИЙ зов — повтор ПОЛОВИНЫ (первый — половина, второй — повтор
        #: полной). Валим именно его.
        if calls["n"] == 3:
            return None, "дочерний замер не отдал JSON (сцена)"
        return real(*a, **kw)

    monkeypatch.setattr(ticc, "_child_tree_counts", _flaky)
    ticc.apply_differential(got, root, "fake_delivery.py", pages, threshold=8)
    swr = got["spawn_work_repeat"]
    assert swr["taken_full"] is True, swr
    assert swr["taken_half"] is False, swr
    assert swr["taken"] is False, swr
    assert "JSON" in (swr["why"] or ""), swr
    rows = _rows(got)
    burner = rows["enforce_delivery_lets_a_child_burn_the_cpu"]
    assert burner["spawn_work_noise_kind"] == ticc.SPAWN_WORK_NOISE_UNMEASURED
    assert "ПОЛОВИННОЙ" in burner["spawn_work_noise_why"], burner
    assert burner["spawn_work_kind"] == "unmeasured", burner


def test_the_repeat_is_ON_by_default_and_the_input_only_removes_it():
    """Умолчание — СНИМАТЬ повтор; вход его ОТНИМАЕТ, а не включает.

    Будь наоборот — ось молчала бы у каждого штатного прогона, и починка
    ADR-1369 приехала бы выключенной, то есть ослаблением под видом починки
    (инв. #16). Вопрос задаётся **AST**: подстрока зачла бы упоминание входа
    в справке.
    """
    tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
    main = next(n for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef) and n.name == "main")
    wired = [c for c in ast.walk(main)
             if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
             and c.func.id == "apply_differential"]
    assert len(wired) == 1, len(wired)
    passed = [a for a in wired[0].args
              if isinstance(a, ast.UnaryOp) and isinstance(a.op, ast.Not)
              and isinstance(a.operand, ast.Attribute)
              and a.operand.attr == "no_spawn_work_repeat"]
    assert len(passed) == 1, ast.dump(wired[0])
    #: И сам параметр двери объявлен ВКЛЮЧЁННЫМ: умолчание живёт в ОДНОМ
    #: месте, и два объявления одного умолчания суть два правила.
    door = next(n for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef)
                and n.name == "apply_differential")
    names = [a.arg for a in door.args.args]
    idx = names.index("work_repeat") - (len(names) - len(door.args.defaults))
    assert door.args.defaults[idx].value is True, ast.dump(
        door.args.defaults[idx])
