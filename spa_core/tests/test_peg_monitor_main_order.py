"""Монитор привязки как программа: уведомление о депеге должно уходить и при запуске `python -m … --run`.

Дефект: `_exposure_line` была определена НИЖЕ блока `if __name__ == "__main__"`. Служба запускает модуль как программу,
`_main()` выполнялся раньше определения, вызов в `_push_peg_break` давал NameError, общий перехват его глотал —
уведомление CRITICAL не уходило. Тесты TRP-06 импортируют модуль и этого не видят. Транспорт перехвачен: наружу ничего не уходит."""
import ast
import json
import logging
import pathlib
import runpy
import sys

import pytest

from spa_core.telegram import push_policy

SRC = pathlib.Path(__file__).resolve().parents[1] / "monitoring" / "peg_monitor.py"


def test_the_main_block_is_the_last_top_level_statement():
    body = ast.parse(SRC.read_text(encoding="utf-8")).body
    idx = [i for i, n in enumerate(body) if isinstance(n, ast.If) and "__main__" in ast.dump(n.test)]
    assert len(idx) == 1
    late = [n.name for n in body[idx[0] + 1:] if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    assert late == [], f"определения после точки запуска недоступны программе: {late}"


def test_a_critical_depeg_pushes_when_the_module_runs_as_a_program(tmp_path, monkeypatch):
    calls, seen = [], {}
    monkeypatch.setattr(push_policy, "push_critical", lambda *a, **k: calls.append((a, k)) or True)
    (tmp_path / "current_positions.json").write_text(json.dumps({"positions": {"aave_v3": 20000.0}}))

    class Stop(Exception):
        pass

    def at_main_time(*a, **k):
        # Вызывается из _main() — в тот момент, когда модуль исполняется как программа. Берём его пространство имён
        # как есть и шлём одно CRITICAL тем же путём, что и рабочий прогон.
        g = sys._getframe(1).f_globals
        assert g["__name__"] == "__main__"
        mon = g["PegStabilityMonitor"](data_path=str(tmp_path), use_alert_dispatcher=False)
        st = g["PegStatus"](adapter_id="aave_v3", asset="USDC", chain="ethereum", current_price=0.95, deviation_pct=5.0,
                            status="CRITICAL", last_checked="t")
        mon._push_peg_break(st, "депег", "сообщение")
        seen["done"] = True
        raise Stop()

    monkeypatch.setattr(logging, "basicConfig", at_main_time)
    monkeypatch.setattr(sys, "argv", ["peg_monitor", "--check", "--data-dir", str(tmp_path)])
    with pytest.raises(Stop):
        runpy.run_path(str(SRC), run_name="__main__")
    assert seen.get("done")
    assert len(calls) == 1, "уведомление о депеге не дошло до ворот отправки при запуске программой"
    assert "Экспозиция" in calls[0][0][3]
