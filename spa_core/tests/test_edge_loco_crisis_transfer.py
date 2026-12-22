# LLM_FORBIDDEN
"""#195 LOCO: детерминизм, три фолда, контроль доминантности, положительный контроль."""
import importlib.util
from pathlib import Path

_p = Path(__file__).resolve().parents[2] / "scripts" / "edge_loco_crisis_transfer.py"
_s = importlib.util.spec_from_file_location("edge_loco", _p)
m = importlib.util.module_from_spec(_s)
_s.loader.exec_module(m)


def test_deterministic_and_three_folds():
    a, b = m.run(), m.run()
    assert a == b and len(a["folds"]) == 3 and a["label"].startswith("bt")


def test_weights_sum_to_one():
    for f in m.run()["folds"]:
        for r in f["rules"].values():
            assert abs(sum(r["weights"].values()) - 1.0) < 2e-3


def test_dominance_artifact_is_caught():
    # положительный контроль: в U_all правила «проходят» только за счёт доминантной книги,
    # без неё перенос НЕ подтверждается.
    full = m.run()["verdict"]
    nodom = m.run(("points_farm",))["verdict"]
    assert full["MINIMAX"]["CANDIDATE"] is True
    assert nodom["MINIMAX"]["CANDIDATE"] is False and nodom["IWL"]["CANDIDATE"] is False


def test_advisory_flags():
    assert m.IS_ADVISORY and m.OUTSIDE_RISKPOLICY
