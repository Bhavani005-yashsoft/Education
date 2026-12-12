from orchestrator.cycles import Cycles


def test_cycles_init():
    c = Cycles()
    assert c is not None
    # pre_market may skip on holiday; just ensure no crash path exists
    assert hasattr(c, "eod_scan")
