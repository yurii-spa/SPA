"""Адрес-ЛЕНТА (`.jsonl`) у меры §6 «Root cause»: три исхода различимы.

Положительный контроль ADR-1169 — авария цикла #1317: раздел носителя назвал
адресом живой журнал ходов `data/allocation_rationale_history.jsonl`, мера
читала его `json.loads` и падала `Extra data: line 2`, то есть отвечала
**`unmeasured`** о ВЕРНОМ адресе и роняла весь критерий §50 в «НЕ ИЗМЕРЕНО:
ЦЕЛОСТНОСТЬ АДРЕСА». Исход «не разобрано» этой правкой НЕ ослаблен — он
остаётся у БИТОЙ строки; добавлена СПОСОБНОСТЬ читать второй формат.

Контроль двусторонний И в обе стороны по РОДУ исхода: лента с ключом → `alive`,
лента без ключа → `dead`, битая лента → `unmeasured`. Проверка только «зелено
на хорошей ленте» пропустила бы дверь, которая на любой ленте отвечает `alive`.

Литеральных дат в этом файле НЕТ, и пометки `FROZEN-DATE-OK` он не несёт: первая
редакция её поставила с причиной `injected-clock`, и сторож претензий ВЕРНО
назвал её `unproven` — часы здесь не вход, мера о свежести вердикта не выносит
вовсе. Отметки записей заменены на значения, датой не являющиеся: календарь
этих сцен не двигает ни в одну сторону.
"""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from spa_core.analytics import root_cause_record_census as rc


def _address(path: str, keys):
    return {"path": path, "kind": "state", "symbol": None, "flags": [],
            "keys": list(keys), "span": path}


class StateLedgerDoorTest(unittest.TestCase):
    """`_load_state` — ЕДИНСТВЕННАЯ дверь к артефакту состояния."""

    def test_the_door_is_the_only_reader_of_state_artefacts(self):
        src = Path(rc.__file__).read_text(encoding="utf-8")
        self.assertNotIn(
            "json.loads(_read_text", src,
            "своё чтение артефакта состояния мимо `_load_state` вернуло бы "
            "второй сайт того же дефекта — ровно то, чем авария #1317 и была")
        self.assertEqual(src.count("_load_state(target)"), 2,
                         "оба читателя обязаны звать ОДНУ дверь")

    def test_a_ledger_with_the_named_key_is_alive(self):
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / "ledger.jsonl").write_text(
                json.dumps({"generated_at": "<отметка записи дня приказа>",
                            "verdict": "HOLD"}, ensure_ascii=False) + "\n"
                + json.dumps({"generated_at": "<отметка записи следующего дня>",
                              "verdict": "HOLD"}, ensure_ascii=False) + "\n",
                encoding="utf-8")
            out = rc.resolve(_address("data/ledger.jsonl", ["verdict"]),
                             Path(tmp), data)
        self.assertEqual(out["state"], "alive", out.get("reason"))

    def test_a_ledger_without_the_named_key_is_dead_not_alive(self):
        """Обратная половина: дверь, отвечающая `alive` всегда, здесь краснеет."""
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / "ledger.jsonl").write_text(
                json.dumps({"verdict": "HOLD"}, ensure_ascii=False) + "\n",
                encoding="utf-8")
            out = rc.resolve(_address("data/ledger.jsonl", ["payback_days"]),
                             Path(tmp), data)
        self.assertEqual(out["state"], "dead", out.get("reason"))

    def test_a_broken_ledger_line_stays_unmeasured_and_names_the_line(self):
        """Третий исход СОХРАНЁН: битая строка — не `dead` и не `alive`."""
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / "ledger.jsonl").write_text(
                json.dumps({"verdict": "HOLD"}, ensure_ascii=False) + "\n"
                + "{это не json\n", encoding="utf-8")
            out = rc.resolve(_address("data/ledger.jsonl", ["verdict"]),
                             Path(tmp), data)
        self.assertEqual(out["state"], "unmeasured", out.get("reason"))
        self.assertIn("строка 2", out["reason"],
                      "причина обязана НАЗЫВАТЬ строку: «не разобрано» без "
                      "адреса перемерить нечем")

    def test_blank_lines_are_not_a_broken_ledger(self):
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / "ledger.jsonl").write_text(
                "\n" + json.dumps({"verdict": "HOLD"}) + "\n\n",
                encoding="utf-8")
            out = rc.resolve(_address("data/ledger.jsonl", ["verdict"]),
                             Path(tmp), data)
        self.assertEqual(out["state"], "alive", out.get("reason"))

    def test_a_single_document_is_still_read_as_one_document(self):
        """Род выбирается СУФФИКСОМ: `.json` не становится лентой."""
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / "one.json").write_text(
                json.dumps({"a": {"b": 1}}), encoding="utf-8")
            out = rc.resolve(_address("data/one.json", ["a.b"]),
                             Path(tmp), data)
        self.assertEqual(out["state"], "alive", out.get("reason"))

    def test_a_ledger_is_not_judged_by_its_first_record_alone(self):
        """Ключ ВТОРОЙ записи обязан находиться — иначе дверь читала бы одну."""
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / "ledger.jsonl").write_text(
                json.dumps({"verdict": "HOLD"}) + "\n"
                + json.dumps({"payback_days": 41.16}) + "\n", encoding="utf-8")
            out = rc.resolve(_address("data/ledger.jsonl", ["payback_days"]),
                             Path(tmp), data)
        self.assertEqual(out["state"], "alive", out.get("reason"))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
