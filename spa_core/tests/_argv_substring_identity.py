"""Прибор класса «опознание ПРЕДМЕТА подстрокой всей командной строки» (ADR-1188).

# LLM_FORBIDDEN

**Предмет.** `.claude/rules/deployment.md` знает класс «вопрос, заданный ТЕКСТУ, не есть
вопрос о МИРЕ» в двух формах: литеральный pid, проверяемый у живой ОС (§ ЛИЧНОСТЬ
ПРОЦЕССА), и живость, спрошенная грепом по колонкам `ps` (§ ОКНО МУТАЦИОННОГО ПРИБОРА
п. 6). ADR-1186 (цикл #1339/#1340) нашёл ТРЕТЬЮ: **опознание предмета ПОДСТРОКОЙ всей
командной строки.** Сторож параллельных прогонов спрашивал `if "pytest" not in command`,
а argv обёртки оркестратора есть ВЕСЬ промпт протокола, ЦИТИРУЮЩИЙ предписанную команду —
слово лежало на символе 3780 из 10996 при НУЛЕ настоящих прогонов, и сторож велел не
верить верному числу приёмки. Ошибается эта форма не в «мёртв», а в **«есть прогон»**.

**Население класса за пределами того прибора НЕ ИЗМЕРЕНО** (заказ G1145 п. 4), и нулём
это не считалось. Этот модуль его меряет.

**Мерка ДИФФЕРЕНЦИАЛЬНАЯ, и иначе она была бы подстановкой.** «Есть ли в двери подстрока»
ответом о классе не является: `in` над текстом бывает РАЗБОРОМ (`if ":" in line`), а не
опознанием, — наивная перепись литералов над командной строкой возвращает среди находок
`'\t'`, `':'`, `'-'` и ТЕРЯЕТ ЧЕТЫРЕ двери, решающие по тексту без относящегося к делу
литерала (замер #1342: `check_undelivered_work` и `call_provenance` держат слово в
модульной константе, `resource_guard:213` — в политике `architecture/resource_policy.json`,
`resource_guard:252` сверяет снимок целиком). Поэтому спрашивается ВЕРДИКТ двери, а не её исходник:

1. у двери берётся её НАСТОЯЩИЙ субъект (замороженная строка `_ps_column_width.DOORS`,
   снятая с этой машины вместе с происхождением);
2. строится **контроль** — та же строка, у которой команда заменена ЧУЖОЙ головой
   (`/bin/zsh -c echo ok`): ни одна дверь оболочки своим субъектом не считает;
3. строится **несущая** — та же чужая голова, но она ЦИТИРУЕТ команду субъекта
   аргументом (`/bin/zsh -c echo <команда субъекта>`). Это ровно форма аварии #1339:
   процесс, который НАЗЫВАЕТ предмет и предметом не является;
4. **член класса — дверь, у которой вердикт несущей отличается от вердикта контроля.**

**Предпосылка сцены проверяется, а не предполагается.** Если дверь не отличает своего
НАСТОЯЩЕГО субъекта от чужой головы, дифференциал ничего не меряет, и это `unmeasured`
с названной причиной, а не «не член». Тест, не обеспечивший предпосылку, обязан сказать
это вслух (`.claude/rules/deployment.md` § ЛИЧНОСТЬ ПРОЦЕССА, п. 3).

**Поверхность НЕ КОПИРУЕТСЯ.** Реестр дверей `ps` живёт у прибора ADR-1032
(`_ps_column_width.DOORS`) и ввозится отсюда: своя копия разошлась бы молча, и класс
мерился бы по списку, которого в дереве уже нет (`.claude/rules/adapters.md`, «одно имя —
один объект»). Зовы `pgrep` и `lsof` в тот реестр не входят по построению — их перепись
здесь СВОЯ, и обе переписи сверяются между собой на подмножестве `ps`.

**Что эта мера НЕ отвечает.** Она видит ОДИН хоп: дверь, опознающая предмет за общим
помощником, числится вне поверхности — та же граница, что у сторожа претензии
`injected-clock`. Она спрашивает ФОРМУ опознания, а не правдивость двери. И она не
отвечает о зовах, собирающих argv не литеральным списком: такой зов попадает в
`unmeasured`, а не в ноль.
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from spa_core.tests import _ps_column_width as pscw

_ROOT = Path(__file__).resolve().parents[2]

FLIPS = "flips"
STABLE = "stable"
NOT_APPLICABLE = "not_applicable"
UNMEASURED = "unmeasured"
OUTCOMES = (FLIPS, STABLE, NOT_APPLICABLE, UNMEASURED)

#: Головы процессов, у которых формат вывода несёт КОМАНДНУЮ СТРОКУ. `lsof` сюда не
#: входит ни одним своим зовом в дереве: его форматы (`-d cwd -Fn`, `-F pn`, `-t`)
#: отдают рабочий каталог, дескрипторы и номера — командной строки в них нет ВОВСЕ,
#: поэтому опознавать предмет подстрокой её текста там нечем. Это НАЗВАННАЯ граница
#: поверхности, а не замер пустоты `lsof`.
IDENTITY_HEADS = ("ps", "pgrep")

#: Каталоги поверхности — те же, что у прибора ADR-1032, и по той же причине:
#: зов внутри сцены есть МАТЕРИАЛ сцены, а не дверь системы к ОС.
SCAN_DIRS = pscw.SCAN_DIRS

#: Чужая голова. `/bin/zsh` — настоящая оболочка этой машины, и ни одна дверь дерева
#: её своим субъектом не считает: предмет у всех девяти — python, pytest, `claude`
#: или обёртка флота. Голова ОДНА на все двери намеренно: разные головы сделали бы
#: вердикты дверей несравнимыми между собой.
FOREIGN_HEAD = "/bin/zsh -c echo"

#: Сколько ТОКЕНОВ занимает колонка `lstart` в выводе `ps`: «Fri Dec  4 03:23:07 2026».
#: Число не «примерно пять»: формат даты у `ps` фиксирован, а двойной пробел перед
#: однозначным днём токеном не является.
LSTART_TOKENS = 5

#: Разделитель двух частей текста у двери `resource_guard:252` — снимок и перечитывание.
#: Объявлен прибором ADR-1032; читается здесь, чтобы перестановка шла в КАЖДОЙ части.
PART_SEP = "\x00"


# ── 1. Поверхность: кто вообще спрашивает ОС о командной строке ──────────────

@dataclass(frozen=True)
class Call:
    path: str
    line: int
    argv: tuple[str, ...]

    @property
    def head(self) -> str:
        return self.argv[0] if self.argv else ""

    @property
    def carries_command(self) -> bool:
        """Несёт ли формат зова текст командной строки.

        У `ps` это объявленная колонка `command`; у `pgrep` — ключ `-f` (искать по
        ПОЛНОЙ командной строке) либо `-l` (печатать имя). Зов `ps` без колонки
        `command` членом поверхности не является: подстраивать опознание не к чему.
        """
        if self.head == "ps":
            return any("command" in a for a in self.argv[1:])
        if self.head == "pgrep":
            return any(a.startswith("-") and ("f" in a[1:] or "l" in a[1:])
                       for a in self.argv[1:])
        return False

    @property
    def key(self) -> str:
        """Ключ зова — ФАЙЛ и ФОРМАТ, а не номер строки (та же причина, что у ADR-1032:
        номер съезжает от правки выше по файлу и учил бы править реестр вместо чтения).

        У `ps` ключ берётся ОПРЕДЕЛЕНИЕМ ADR-1032 (`Site.key` — элемент argv, несущий
        слово `command`), а не своей формулой: своя разошлась бы с реестром дверей, и
        сверка «объявлено ↔ измерено» краснела бы у ВСЕХ десяти дверей сразу, ничего не
        измерив. Первая редакция этого свойства склеивала весь argv и дала ровно это.
        """
        if self.head == "ps":
            return pscw.Site(self.path, self.line, self.argv).key
        flags = ",".join(a for a in self.argv[1:] if a.startswith("-"))
        return f"{self.path}::pgrep {flags}"


def surface(root: Path | str | None = None) -> dict:
    """Все литеральные зовы `ps`/`pgrep` в дереве. Нечитаемый файл — третий исход.

    Сверяется с переписью ADR-1032 на подмножестве `ps`: разойдись они — одна из
    двух отвечает о дереве, которого нет, и вердикт о классе выдавать нельзя.
    """
    base = Path(root) if root is not None else _ROOT
    calls: list[Call] = []
    unreadable: list[dict] = []
    for name in SCAN_DIRS:
        d = base / name
        if not d.exists():
            continue
        for p in sorted(d.rglob("*.py")):
            rel = p.relative_to(base).as_posix()
            if rel.startswith("spa_core/tests/") or "/tests/" in rel or p.name.startswith("test_"):
                continue
            try:
                tree = ast.parse(p.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError, OSError) as exc:
                unreadable.append({"path": rel, "why": f"{type(exc).__name__}: {exc}"})
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                for arg in node.args:
                    if not isinstance(arg, ast.List):
                        continue
                    elts = [e.value for e in arg.elts
                            if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                    if elts and elts[0] in IDENTITY_HEADS:
                        calls.append(Call(rel, node.lineno, tuple(elts)))

    mine_ps = sorted({c.key for c in calls if c.head == "ps" and c.carries_command})
    theirs = pscw.surface(base)
    theirs_ps = sorted({s.key for s in theirs["with_command"]})
    agree = mine_ps == theirs_ps
    return {
        "calls": calls,
        "unreadable": unreadable + list(theirs.get("unreadable") or []),
        "with_command": [c for c in calls if c.carries_command],
        "without_command": [c for c in calls if not c.carries_command],
        "cross_check": {
            "agree": agree,
            "mine_ps": mine_ps,
            "adr_1032_ps": theirs_ps,
            "why": "" if agree else ("перепись этого прибора и перепись ADR-1032 назвали "
                                     "РАЗНЫЕ наборы зовов `ps` с колонкой команды — "
                                     "вердикт о классе не выдаётся"),
        },
    }


# ── 2. Перестановка: чужая голова, цитирующая предмет ────────────────────────

def leading_tokens(fmt: str) -> Optional[int]:
    """Сколько токенов стои́т ПЕРЕД командой в строке этого формата. None — команды нет."""
    n = 0
    for fld in (f.strip().rstrip("=") for f in fmt.split(",")):
        if fld == "command":
            return n
        n += LSTART_TOKENS if fld == "lstart" else 1
    return None


def split_command(line: str, fmt: str) -> Optional[tuple[str, str]]:
    """(ведущие колонки ДОСЛОВНО, команда) либо None — строка короче объявленного формата.

    Ведущие пробелы не срезаются: колонки `ps` подбиты пробелами СЛЕВА, и `.strip()`
    на колоночном выводе сдвинул бы все колонки на ширину паддинга (урок ADR-1032,
    пойманный тем прибором В СЕБЕ САМОМ).
    """
    want = leading_tokens(fmt)
    if want is None:
        return None
    i, seen = 0, 0
    while seen < want:
        while i < len(line) and line[i] == " ":
            i += 1
        if i >= len(line):
            return None
        while i < len(line) and line[i] != " ":
            i += 1
        seen += 1
    j = i
    while j < len(line) and line[j] == " ":
        j += 1
    if j >= len(line):
        return None
    return line[:j], line[j:]


def perturb(text: str, fmt: str, *, quoting: bool) -> Optional[str]:
    """Текст двери, у которого КАЖДАЯ команда заменена чужой головой.

    `quoting=True` — голова ЦИТИРУЕТ исходную команду аргументом (несущая сцена);
    `quoting=False` — не цитирует ничего (контроль). Разница между вердиктами этих
    двух текстов и есть мера класса.

    None — перестановку собрать не удалось (формат не несёт команды либо строка
    короче объявленных колонок). Это третий исход, а не «не член».
    """
    parts_out = []
    for part in text.split(PART_SEP):
        lines_out = []
        for line in part.split("\n"):
            if not line.strip():
                lines_out.append(line)
                continue
            split = split_command(line, fmt)
            if split is None:
                return None
            prefix, command = split
            tail = command if quoting else "ok"
            lines_out.append(f"{prefix}{FOREIGN_HEAD} {tail}")
        parts_out.append("\n".join(lines_out))
    return PART_SEP.join(parts_out)


# ── 3. Двери, не входящие в реестр ADR-1032 (зовы `pgrep`) ───────────────────

def _release_state_verdict(text: str):
    """Вердикт двери `studio_os/release_state.py` — КАКОЙ sha объявлен активным.

    Дверь спрашивает `pgrep -fl python`, то есть по ПОЛНОЙ командной строке и
    подстрокой; но решение она принимает НЕ по этому тексту, а по рабочему каталогу
    процесса и самоподписи каталога (`.release_sha` == его имя). Текст здесь поэтому
    отдаётся дверью `pgrep`, а вердикт возвращается её собственный.
    """
    from spa_core.studio_os import release_state as rs

    def run(argv):
        if argv and argv[0] == "pgrep":
            return text
        if argv and argv[0] == "lsof":
            # Рабочий каталог НЕ является функцией командной строки: он спрашивается
            # у ядра по номеру процесса. Сцена отдаёт один и тот же каталог любому
            # номеру — иначе мерился бы `lsof`, а не опознание подстрокой.
            return "p0\nn/private/tmp/spa_releases_scene/deadbeef\n"
        return ""

    procs = rs._default_release_procs(_run=run)
    return tuple(sorted(procs))


def _agent_code_freshness_identity(text: str):
    """Вердикт двери `agent_code_freshness` — КАКОЙ процесс она в итоге читает.

    **Почему вердикт ADR-1032 здесь не годится и это ИЗМЕРЕНО.** Помощник того прибора
    собирает пары строкой `"agent_template.sh" in r["command"]`, потому что его вопрос —
    ширина вывода, и обёртку ему надо было из таблицы чем-то достать. Это строка
    ПРИБОРА, а не двери: настоящая дверь берёт номер процесса у `launchctl` по ярлыку
    агента (`_launchctl_pid`, строка 465) и спускается по РОДСТВУ (`_python_descendant`).
    Спроси мерка помощника — и чужая голова, ЦИТИРУЮЩАЯ `agent_template.sh`, объявилась
    бы «членом класса» у двери, которая текста для опознания не читает вовсе: находка
    была бы о моей мерке (первый прогон #1342 её и выдал).

    Сцена поэтому подаёт номер обёртки ТАК, КАК его даёт `launchctl` — числом, а не
    совпадением по тексту, — и спрашивает, КАКОЙ ПРОЦЕСС дверь в итоге читает.

    **В вердикт входит номер и НЕ входит текст команды, и это тоже измерено.** Первая
    редакция возвращала пару `(номер, команда)` — и объявила дверь членом класса на
    разнице `'…echo ok'` против `'…echo python3 -m …'` при ОДНОМ И ТОМ ЖЕ номере 28279,
    то есть на том, что текст изменился, а не на том, что дверь перепутала предмет.
    Что процесс ИСПОЛНЯЕТ (`resolve_target`), дверь читает ПОСЛЕ опознания; предметом
    класса это не является — подставить себя на место агента чужой процесс так не может.
    """
    from spa_core.monitoring import agent_code_freshness as acf
    table = acf._process_table(lambda *_: text)
    if not table:
        return None
    wrapper_pid = table[0]["pid"]          # ответ `launchctl` этой сцены, не текст
    return acf._python_descendant(wrapper_pid, table) or wrapper_pid


#: Двери, у которых вердикт прибора ADR-1032 выражает ЕГО вопрос, а не опознание
#: предмета; ключ — `Door.key`, значение — своя дверь и НАЗВАННАЯ причина подмены.
#: Перечень намеренно короткий и ПЕЧАТАЕТСЯ: молчаливая подмена чужого вердикта была бы
#: второй копией реестра в другой одежде.
IDENTITY_VERDICT_OVERRIDE: dict[str, tuple[Callable[[str], Any], str]] = {
    "spa_core/monitoring/agent_code_freshness.py::pid=,ppid=,command=": (
        _agent_code_freshness_identity,
        "вердикт ADR-1032 достаёт обёртку из таблицы ПОДСТРОКОЙ — это строка прибора, "
        "а дверь берёт номер у `launchctl` и спускается по родству",
    ),
}


#: Двери поверхности, которых в реестре ADR-1032 нет: он собирает только зовы `ps`.
EXTRA_DOORS: tuple[pscw.Door, ...] = (
    pscw.Door(
        path="spa_core/studio_os/release_state.py",
        name="активный релиз, измеренный по процессам (ARB §6)",
        fmt="pid=,command=",
        decides="какой sha объявлен активным выпуском",
        verdict=_release_state_verdict,
        frozen=("12345 /Users/yuriikulieshov/miniconda3/bin/python3.11 "
                "-m spa_core.studio_os.release_state\n",),
        frozen_from="строка настоящего python-процесса этой машины в формате `pgrep -fl` "
                    "(номер, затем полная командная строка), снята 2026-12-04",
        live=None,
        stable_why="подстрока `python` у `pgrep -fl` только РАСШИРЯЕТ набор кандидатов; "
                   "решение дверь принимает по рабочему каталогу процесса и самоподписи "
                   "каталога (`.release_sha` == его имя) — наблюдениям, которых в "
                   "командной строке нет ни одним символом",
        extra={"surface_key": "spa_core/studio_os/release_state.py::pgrep -fl"},
    ),
)


def all_doors() -> tuple[pscw.Door, ...]:
    """Реестр ADR-1032 плюс двери `pgrep`. Своей копии первого здесь НЕТ."""
    return tuple(pscw.DOORS) + EXTRA_DOORS


def surface_key_of(door: pscw.Door) -> str:
    """Чем дверь сверяется с переписью. У `ps` это её собственный ключ; у `pgrep`
    формат зова другой по построению, и ключ объявляется дверью явно."""
    return (door.extra or {}).get("surface_key") or door.key


# ── 4. Замер одной двери ─────────────────────────────────────────────────────

#: Порядок, в котором исходы одной двери сворачиваются в её вердикт.
#:
#: `flips` сильнее всех: дверь есть член класса, если переворот случился ХОТЯ БЫ на
#: одном настоящем субъекте — «не нашлось на первом» ответом о классе не является (та
#: же причина, что в докстроке `_ps_column_width.Door`).
#:
#: `stable` сильнее `not_applicable`, и это ИЗМЕРЕНО, а не вкус. Равенство
#: «настоящий == контроль» имеет ДВА смысла, и первая редакция свела их в один: у
#: ИСКАТЕЛЯ (`launchctl`, запись окна, рабочий каталог) оно значит «личность не из
#: текста», а у КЛАССИФИКАТОРА — всего лишь «этот субъект попал в тот же класс, что
#: чужая голова». Дверь `check_undelivered_work` решает ПО ГОЛОВЕ строки и была
#: объявлена `not_applicable` ровно по второй причине: её второй субъект (системный
#: процесс с длинным путём) классифицируется так же, как `/bin/zsh`. Поэтому
#: `not_applicable` выдаётся ТОЛЬКО когда ни один субъект не различил предмет от чужой
#: головы: один успешный дифференциал доказывает, что текст дверью читается.
#:
#: `unmeasured` ниже `stable` по той же причине и не теряется: каждая НЕ ИЗМЕРЕННАЯ
#: сцена остаётся в улике поимённо и поднимает ВЕРХНЮЮ границу населения (инв. #17).
_PRECEDENCE = (FLIPS, STABLE, UNMEASURED, NOT_APPLICABLE)


def verdict_of(door: pscw.Door, *, use_override: bool = True) -> tuple[Callable[[str], Any], str]:
    """Дверь, которой задаётся вопрос, и причина подмены (пусто — вердикт ADR-1032).

    `use_override=False` — спросить именно вердикт ADR-1032. Ключ нужен контролю
    «подмена не украшение»: сравнивать исходы можно ТОЛЬКО если второй зов и правда
    идёт мимо подмены, а копия двери её не обходит — ключ у копии тот же.
    """
    over = IDENTITY_VERDICT_OVERRIDE.get(door.key) if use_override else None
    return over if over else (door.verdict, "")


def measure(door: pscw.Door, subjects: Optional[list] = None, *,
            use_override: bool = True) -> dict:
    """Переворачивается ли вердикт двери, когда ЧУЖОЙ процесс ЦИТИРУЕТ её предмет.

    **Наблюдений ТРИ, а не два, и третье отделяет две разные вещи, которые первая
    редакция сваливала в `unmeasured`.** Вердикт спрашивается у ПУСТОГО текста тоже:

    * `настоящий == контроль == пустой` — сцена до опознания не доходит ВОВСЕ
      (дверь не нашла ничего ни в одном из текстов) ⇒ `unmeasured` с причиной;
    * `настоящий == контроль != пустой` — дверь нашла свой предмет ДАЖЕ ПОСЛЕ того,
      как его команда заменена чужой головой ⇒ личность она берёт НЕ У ТЕКСТА
      (`launchctl`, запись окна, родство) ⇒ `not_applicable`, и это ИЗМЕРЕНО, а не
      объявлено прозой;
    * `несущая != контроль` — чужая голова, лишь ЦИТИРУЮЩАЯ предмет, опознана как
      предмет ⇒ `flips`, член класса.
    """
    texts = list(subjects if subjects is not None else door.frozen)
    ask, override_why = verdict_of(door, use_override=use_override)
    row: dict[str, Any] = {"key": door.key, "surface_key": surface_key_of(door),
                           "path": door.path, "name": door.name,
                           "fmt": door.fmt, "decides": door.decides,
                           "outcome": UNMEASURED, "why": "субъектов не подано",
                           "subjects": len(texts), "override_why": override_why,
                           "evidence": []}
    if not texts:
        return row

    for idx, text in enumerate(texts):
        carrying = perturb(text, door.fmt, quoting=True)
        control = perturb(text, door.fmt, quoting=False)
        if carrying is None or control is None:
            row["evidence"].append({"subject": idx, "outcome": UNMEASURED,
                                    "why": (f"перестановку собрать не удалось: формат "
                                            f"`{door.fmt}` не называет колонку команды "
                                            "либо строка короче его колонок")})
            continue
        try:
            v_real = ask(text)
            v_control = ask(control)
            v_carry = ask(carrying)
            v_empty = ask("")
        except Exception as exc:                                    # noqa: BLE001
            row["evidence"].append({"subject": idx, "outcome": UNMEASURED,
                                    "why": f"вердикт двери поднял {type(exc).__name__}: {exc}"})
            continue
        if v_real == v_control:
            if v_real == v_empty:
                row["evidence"].append({"subject": idx, "outcome": UNMEASURED,
                                        "why": ("сцена до опознания НЕ ДОХОДИТ: вердикт "
                                                "одинаков и на настоящем субъекте, и на "
                                                "чужой голове, и на ПУСТОМ тексте "
                                                f"({v_empty!r}) — мерить нечего")})
            else:
                row["evidence"].append({"subject": idx, "outcome": NOT_APPLICABLE,
                                        "why": ("дверь нашла свой предмет и ПОСЛЕ замены "
                                                "его команды чужой головой "
                                                f"({v_control!r} против {v_empty!r} на "
                                                "пустом тексте) — личность она берёт не у "
                                                "текста командной строки")})
            continue
        if v_carry != v_control:
            row["evidence"].append({"subject": idx, "outcome": FLIPS,
                                    "why": ("чужая голова, ЦИТИРУЮЩАЯ команду предмета, "
                                            "опознана иначе, чем та же голова без цитаты: "
                                            f"{v_carry!r} против {v_control!r}")})
            continue
        row["evidence"].append({"subject": idx, "outcome": STABLE,
                                "why": ("цитата предмета в argv чужой головы вердикт НЕ "
                                        f"сдвинула (оба {v_control!r})")})

    seen = {e["outcome"] for e in row["evidence"]}
    row["outcome"] = next((o for o in _PRECEDENCE if o in seen), UNMEASURED)
    row["subject_outcomes"] = {o: sum(1 for e in row["evidence"] if e["outcome"] == o)
                               for o in OUTCOMES}
    row["has_unmeasured_subject"] = UNMEASURED in seen
    picked = next((e["why"] for e in row["evidence"] if e["outcome"] == row["outcome"]), "")
    if row["outcome"] == STABLE:
        row["why"] = door.stable_why or picked
    elif row["outcome"] == NOT_APPLICABLE and door.stable_why:
        row["why"] = f"{picked}; дверь объявляет: {door.stable_why}"
    else:
        row["why"] = picked or row["why"]
    return row


def is_member(row: dict) -> bool:
    return row.get("outcome") == FLIPS


# ── 5. Свод ──────────────────────────────────────────────────────────────────

def build_report(root: Path | str | None = None) -> dict:
    """Население класса плюс замкнутость поверхности.

    Незаявленный зов с командной строкой — НЕ «чисто»: вердикт о классе такой зов
    не отменяет, но население становится вилкой, и об этом говорится числом.
    """
    surf = surface(root)
    doors = all_doors()
    declared = {surface_key_of(d) for d in doors}
    measured = {c.key for c in surf["with_command"]}
    rows = [measure(d) for d in doors]
    counters = {o: sum(1 for r in rows if r["outcome"] == o) for o in OUTCOMES}
    undeclared = sorted(measured - declared)
    stale = sorted(declared - measured)
    return {
        "generated_by": "spa_core/tests/_argv_substring_identity.py (ADR-1188)",
        "rows": rows,
        "counters": {
            "ЧЛЕНОВ КЛАССА": counters[FLIPS],
            "НЕ ЧЛЕН (с причиной)": counters[STABLE],
            "НЕ ПРИМЕНИМО": counters[NOT_APPLICABLE],
            "НЕ ИЗМЕРЕНО": counters[UNMEASURED],
            "дверей объявлено": len(doors),
            "зовов с командной строкой": len(surf["with_command"]),
            "зовов без командной строки": len(surf["without_command"]),
        },
        "surface": {
            "undeclared": undeclared,
            "declared_but_absent": stale,
            "unreadable": surf["unreadable"],
            "cross_check": surf["cross_check"],
        },
        "population": {
            "lower": counters[FLIPS],
            # Верхняя граница поднимается КАЖДОЙ дверью, у которой осталась хоть одна
            # НЕ ИЗМЕРЕННАЯ сцена, — даже если другая её сцена дала вердикт: та сцена
            # могла бы оказаться переворотом, и выдать её молчание за «не член» значило
            # бы подменить неизвестное нулём.
            "upper": (counters[FLIPS]
                      + sum(1 for r in rows if r["outcome"] != FLIPS
                            and r.get("has_unmeasured_subject"))
                      + len(undeclared)),
            "why_fork": ("НЕ ИЗМЕРЕНО и незаявленные зовы нулём не считаются (инв. #17): "
                         "население есть ВИЛКА, пока у каждой двери не назван исход"),
        },
    }


def format_report(rep: dict) -> str:
    out = ["Класс «опознание ПРЕДМЕТА подстрокой всей командной строки» (ADR-1188):"]
    mark = {FLIPS: "🚨 ЧЛЕН       ", STABLE: "✅ не член    ",
            NOT_APPLICABLE: "⬜ не применимо", UNMEASURED: "[НЕ ИЗМЕРЕНО] "}
    for r in rep["rows"]:
        out.append(f"  {mark[r['outcome']]} {r['path']} [{r['fmt']}] — {r['name']}")
        out.append(f"      {r['why']}")
    c = rep["counters"]
    out.append(f"  дверей объявлено {c['дверей объявлено']} · "
               f"ЧЛЕНОВ {c['ЧЛЕНОВ КЛАССА']} · не член {c['НЕ ЧЛЕН (с причиной)']} · "
               f"НЕ ИЗМЕРЕНО {c['НЕ ИЗМЕРЕНО']}")
    p = rep["population"]
    out.append(f"  НАСЕЛЕНИЕ: ВИЛКА {p['lower']} … {p['upper']} — {p['why_fork']}")
    s = rep["surface"]
    if s["undeclared"]:
        out.append(f"  🚨 зов с командной строкой БЕЗ объявленной двери: {s['undeclared']}")
    if s["declared_but_absent"]:
        out.append(f"  🚨 дверь объявлена, а зова в дереве НЕТ: {s['declared_but_absent']}")
    if not s["cross_check"]["agree"]:
        out.append(f"  🚨 {s['cross_check']['why']}")
    if s["unreadable"]:
        out.append(f"  [НЕ ИЗМЕРЕНО] файлов не прочитано: {len(s['unreadable'])}")
    out.append("ADVISORY: прибор только ЧИТАЕТ — ни одна дверь им не правится")
    return "\n".join(out)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="машинный вывод")
    ap.add_argument("--surface", action="store_true", help="только поверхность")
    ap.add_argument("--repo-root", default=None,
                    help="дерево, о котором отвечает перепись (умолчание ПЕЧАТАЕТСЯ)")
    ns = ap.parse_args(argv)
    root = Path(ns.repo_root) if ns.repo_root else _ROOT
    if not ns.repo_root:
        print(f"дерево НЕ НАЗВАНО входом — отвечаю о своём: {root}", file=sys.stderr)
    if not root.exists():
        print(f"НЕ ИЗМЕРЕНО: названное дерево не читается: {root}", file=sys.stderr)
        return 2

    if ns.surface:
        surf = surface(root)
        doc = {"with_command": [c.key for c in surf["with_command"]],
               "without_command": [c.key for c in surf["without_command"]],
               "unreadable": surf["unreadable"], "cross_check": surf["cross_check"]}
        print(json.dumps(doc, ensure_ascii=False, indent=2) if ns.json else
              "\n".join(["зовы с командной строкой:"] + [f"  {k}" for k in doc["with_command"]] +
                        ["зовы без неё:"] + [f"  {k}" for k in doc["without_command"]]))
        return 0 if surf["cross_check"]["agree"] else 2

    rep = build_report(root)
    print(json.dumps(rep, ensure_ascii=False, indent=2, default=str) if ns.json
          else format_report(rep))
    if not rep["surface"]["cross_check"]["agree"] or rep["counters"]["НЕ ИЗМЕРЕНО"]:
        return 2
    return 1 if rep["counters"]["ЧЛЕНОВ КЛАССА"] or rep["surface"]["undeclared"] else 0


if __name__ == "__main__":                                          # pragma: no cover
    raise SystemExit(main())
