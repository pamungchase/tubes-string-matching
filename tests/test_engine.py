import random
import re

import pytest

from engine.benchmark import build_comparison_table, run_suite
from engine.datasets import SCENARIO_ORDER, build_scenario, theoretical_bounds
from engine.matchers import (RecursionGuardError, naive_iterative, naive_recursive)


def ref_positions(t, p):
    return [m.start() for m in re.finditer("(?=" + re.escape(p) + ")", t)]


def test_matches_reference_random():
    rng = random.Random(1)
    for _ in range(300):
        t = "".join(rng.choices("ab", k=rng.randint(0, 40)))
        p = "".join(rng.choices("ab", k=rng.randint(1, 5)))
        a, b = naive_iterative(t, p), naive_recursive(t, p)
        assert a.positions == b.positions == ref_positions(t, p)
        assert a.comparisons == b.comparisons


def test_pattern_longer_than_text():
    for f in (naive_iterative, naive_recursive):
        r = f("ab", "abc")
        assert r.positions == [] and r.comparisons == 0


def test_empty_pattern():
    for f in (naive_iterative, naive_recursive):
        with pytest.raises(ValueError):
            f("abc", "")


@pytest.mark.parametrize("n", [1, 10, 50, 500])
def test_scenario_comparison_formulas(n):
    pat = "bit.ly/gratis"
    m = len(pat)
    t, p, _ = build_scenario("best", n, pat)
    assert len(t) == n
    assert naive_iterative(t, p).comparisons == theoretical_bounds(n, m)[0]
    t, p, _ = build_scenario("worst", n, pat)
    assert naive_iterative(t, p).comparisons == theoretical_bounds(n, len(p))[1]
    for sc in SCENARIO_ORDER:
        assert len(build_scenario(sc, n, pat)[0]) == n


def test_recursion_guard():
    with pytest.raises(RecursionGuardError):
        naive_recursive("a" * 5000, "ab", max_depth=1000)
    assert naive_recursive("a" * 3000, "ab", max_depth=5000).count == 0


def test_suite_and_table():
    df, raw = run_suite(["best", "worst"], [1, 10, 200], "abc", repeats=2, warmup=0, max_depth=150)
    assert (df[(df.algorithm == "rekursif") & (df.n == 200)].status == "SKIPPED_RECURSION_GUARD").all()
    ok = df[df.status == "OK"]
    assert ok.consistent.dropna().all()
    comp = build_comparison_table(df)
    assert len(comp) == 6
