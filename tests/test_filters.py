from virtualmouse.filters import OneEuroFilter


def test_first_value_passes_through():
    assert OneEuroFilter()(5.0, 0.0) == 5.0


def test_smooths_jitter():
    f = OneEuroFilter(min_cutoff=1.0, beta=0.0)
    out = [f(100 + (3 if i % 2 else -3), i / 30) for i in range(60)]
    assert max(out[30:]) - min(out[30:]) < 2


def test_converges_on_step():
    f = OneEuroFilter(min_cutoff=1.0, beta=0.05)
    f(0.0, 0.0)
    for i in range(1, 60):
        y = f(100.0, i / 30)
    assert abs(y - 100) < 1
