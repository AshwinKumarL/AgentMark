from riskbench.analysis.tests import bootstrap_interval, cliffs_delta, holm, jonckheere_terpstra


def test_holm_and_cliffs_delta():
    assert holm([0.01, 0.04]) == [0.02, 0.04]
    assert cliffs_delta([2, 3], [0, 1]) == 1.0


def test_bootstrap_interval_contains_constant():
    assert bootstrap_interval([4, 4, 4], samples=100, seed=2) == (4.0, 4.0)


def test_jt_detects_order():
    result = jonckheere_terpstra([[0, 1], [3, 4], [6, 7]], permutations=100, seed=1)
    assert result["statistic"] > 0
    assert 0 < result["p_value"] <= 1
