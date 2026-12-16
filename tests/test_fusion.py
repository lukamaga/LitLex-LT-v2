import numpy as np

from fusion import against_dense, count_top, minmax, mix, zscore


def test_minmax_goes_from_zero_to_one():
    assert minmax(np.array([2.0, 4.0, 6.0])).tolist() == [0.0, 0.5, 1.0]
    assert minmax(np.array([3.0, 3.0])).tolist() == [0.0, 0.0]


def test_zscore_has_mean_zero():
    scores = zscore(np.array([1.0, 2.0, 3.0]))
    assert abs(scores.mean()) < 0.000001
    assert abs(scores.std() - 1) < 0.000001
    assert zscore(np.array([5.0, 5.0])).tolist() == [0.0, 0.0]


def test_mix_uses_the_weight():
    result = mix(np.array([1.0, 0.0]), np.array([0.0, 1.0]), 0.8)
    assert abs(result[0] - 0.8) < 0.000001
    assert abs(result[1] - 0.2) < 0.000001


def test_counts_against_dense():
    rows = [
        {"wording": "legal", "ranks": {"dense": 1, "rrf": 7}},
        {"wording": "everyday", "ranks": {"dense": None, "rrf": 5}},
        {"wording": "everyday", "ranks": {"dense": 2, "rrf": 2}},
    ]
    assert count_top(rows, "rrf") == "2/3 (67%)"
    assert count_top(rows, "rrf", "everyday") == "2/2 (100%)"
    assert against_dense(rows, "rrf") == (1, 1)
