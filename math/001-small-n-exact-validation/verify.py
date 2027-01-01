#!/usr/bin/env python3
"""Standalone pure-stdlib verifier for M01 (Small-N Exact Validation Math).

MIT License (see ../../LICENSE and ../LICENSE).
Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.

Usage:
    py -3 math/001-small-n-exact-validation/verify.py
    python3 math/001-small-n-exact-validation/verify.py
"""

from __future__ import annotations

import itertools
import math
import sys
from fractions import Fraction


def exact_sign_flip_pvalue(diffs: list[Fraction], delta: Fraction = Fraction(0)) -> Fraction:
    """Exact two-sided paired sign-flip permutation p-value under constant shift delta."""
    n = len(diffs)
    if n < 1 or n > 12:
        raise ValueError(f"Exact enumeration supports 1 <= N <= 12, got N={n}")
    shifted = [d - delta for d in diffs]
    observed = abs(sum(shifted, Fraction(0)))
    total = 1 << n
    extreme = 0
    for signs in itertools.product((-1, 1), repeat=n):
        stat = abs(sum((s * v for s, v in zip(signs, shifted)), Fraction(0)))
        if stat >= observed:
            extreme += 1
    return Fraction(extreme, total)


def exact_subset_mean_ci(
    diffs: list[Fraction], alpha: Fraction = Fraction(1, 20)
) -> tuple[Fraction, Fraction] | None:
    """Exact closed-form inversion CI for T(s, delta) = |sum s_i (d_i - delta)|.

    By the Subset-Mean Contiguity Theorem (M01 §2.2), for alpha in (0, 1/2] and
    k_alpha = floor(alpha * 2^(N-1)):
      - If k_alpha == 0, the acceptance set is unbounded (returns None).
      - If k_alpha >= 1, the exact acceptance set {delta : p_two_sided(delta) > alpha}
        is always the single closed contiguous interval [m_(k_alpha), m_(2^N - k_alpha)]
        over the sorted 2^N - 1 non-empty subset means of diffs.
    """
    n = len(diffs)
    if n < 1 or n > 12:
        raise ValueError(f"Exact enumeration supports 1 <= N <= 12, got N={n}")
    if not (Fraction(0) < alpha <= Fraction(1, 2)):
        raise ValueError(f"Expected 0 < alpha <= 1/2, got alpha={alpha}")
    k_alpha = int(alpha * (1 << (n - 1)))
    if k_alpha == 0:
        return None
    means: list[Fraction] = []
    for mask in range(1, 1 << n):
        total = Fraction(0)
        size = 0
        for i in range(n):
            if (mask >> i) & 1:
                total += diffs[i]
                size += 1
        means.append(total / size)
    means.sort()
    return (means[k_alpha - 1], means[(1 << n) - k_alpha - 1])


def exact_inversion_ci_analysis(
    diffs: list[Fraction], alpha: Fraction = Fraction(1, 20)
) -> dict[str, object]:
    """Compute exact constant-shift sign-flip inversion acceptance set over R.

    For each sign vector s in {-1, +1}^N, |sum s_i (d_i - delta)| >= |sum (d_i - delta)|
    is a linear inequality in delta whose endpoints are determined by the roots of
    (sum s_i - N) * delta = sum s_i d_i - sum d_i   (plus sign)
    (sum s_i + N) * delta = sum s_i d_i + sum d_i   (minus sign).
    """
    n = len(diffs)
    if n < 1 or n > 12:
        raise ValueError(f"Exact enumeration supports 1 <= N <= 12, got N={n}")
    if not (Fraction(0) < alpha <= Fraction(1, 2)):
        raise ValueError(f"Expected 0 < alpha <= 1/2, got alpha={alpha}")
    p_min = Fraction(1, 1 << (n - 1))
    if p_min > alpha:
        return {
            "unbounded": True,
            "hull": None,
            "contiguous": True,
            "accepted_intervals": None,
            "critical_points": [],
        }

    sum_d = sum(diffs, Fraction(0))
    crit: set[Fraction] = set()
    for signs in itertools.product((-1, 1), repeat=n):
        sum_s = sum(signs)
        sum_sd = sum((s * d for s, d in zip(signs, diffs)), Fraction(0))
        if sum_s != n:
            crit.add(Fraction(sum_sd - sum_d, sum_s - n))
        if sum_s != -n:
            crit.add(Fraction(sum_sd + sum_d, sum_s + n))

    points = sorted(crit)
    # Check each open interval between consecutive critical points plus each critical point itself.
    # For delta below points[0] or above points[-1], verify p(delta) <= alpha (unbounded tails?).
    left_probe = points[0] - Fraction(1)
    right_probe = points[-1] + Fraction(1)
    if exact_sign_flip_pvalue(diffs, left_probe) > alpha or exact_sign_flip_pvalue(diffs, right_probe) > alpha:
        return {
            "unbounded": True,
            "hull": None,
            "contiguous": True,
            "accepted_intervals": None,
            "critical_points": points,
        }

    accepted_segments: list[tuple[Fraction, Fraction, bool, bool]] = []
    # Sample open intervals (p_i, p_{i+1}) and closed points p_i.
    def add_point_or_open(lo: Fraction, hi: Fraction, lo_inc: bool, hi_inc: bool) -> None:
        if accepted_segments:
            prev_lo, prev_hi, prev_li, prev_hi_inc = accepted_segments[-1]
            if prev_hi == lo and (prev_hi_inc or lo_inc):
                accepted_segments[-1] = (prev_lo, hi, prev_li, hi_inc)
                return
        accepted_segments.append((lo, hi, lo_inc, hi_inc))

    for i, pt in enumerate(points):
        if exact_sign_flip_pvalue(diffs, pt) > alpha:
            add_point_or_open(pt, pt, True, True)
        if i + 1 < len(points):
            mid = (pt + points[i + 1]) / 2
            if exact_sign_flip_pvalue(diffs, mid) > alpha:
                add_point_or_open(pt, points[i + 1], False, False)

    contiguous = len(accepted_segments) == 1
    hull = (accepted_segments[0][0], accepted_segments[-1][1]) if accepted_segments else None
    return {
        "unbounded": False,
        "hull": hull,
        "contiguous": contiguous,
        "accepted_intervals": accepted_segments,
        "critical_points": points,
    }


def p_min_exact(n: int, zero_ties: int = 0) -> Fraction:
    """Exact two-sided sign-flip minimum attainable p-value with zero_ties exact zeros."""
    if zero_ties < 0 or zero_ties >= n:
        raise ValueError(f"Expected 0 <= zero_ties < n, got n={n}, zero_ties={zero_ties}")
    # With z exact zero differences, 2^(z+1) sign vectors tie the observed maximum |sum d_i|
    # (the factor of 2 is global sign flip; the 2^z factor flips zero entries freely).
    return Fraction(1 << (zero_ties + 1), 1 << n)


def max_holm_m(p_min: Fraction, alpha: Fraction = Fraction(1, 20)) -> int:
    """Largest Holm-Bonferroni family size m such that p_min <= alpha / m."""
    if p_min > alpha:
        return 0
    return int(alpha // p_min)


def holm_bonferroni(p_values: list[Fraction]) -> list[Fraction]:
    """Holm-Bonferroni step-down adjusted p-values preserving original index order."""
    m = len(p_values)
    indexed = sorted(enumerate(p_values), key=lambda kv: kv[1])
    adjusted = [Fraction(0)] * m
    running_max = Fraction(0)
    for rank_idx, (orig_idx, p_val) in enumerate(indexed):
        factor = m - rank_idx
        candidate = min(Fraction(1), factor * p_val)
        running_max = max(running_max, candidate)
        adjusted[orig_idx] = running_max
    return adjusted


def exact_hf7_quantile(sorted_vals: list[float], q_num: int) -> float:
    """Exact integer Hyndman-Fan Type 7 quantile with zero-remainder short-circuit."""
    n = len(sorted_vals)
    if n < 1:
        raise ValueError("Empty sample")
    if not (0 <= q_num <= 100):
        raise ValueError(f"q_num must be in 0..100, got {q_num}")
    h_num = (n - 1) * q_num
    k = h_num // 100
    r = h_num % 100
    if r == 0:
        val = sorted_vals[k]
        if not math.isfinite(val):
            raise ValueError("Non-finite quantile endpoint")
        return val
    lo = sorted_vals[k]
    hi = sorted_vals[k + 1]
    if not (math.isfinite(lo) and math.isfinite(hi)):
        raise ValueError("Non-finite interpolation endpoint")
    return lo + (r / 100.0) * (hi - lo)


def hf7_identifiable(n: int, q_num: int, m_censored: int) -> bool:
    """Exact integer right-censoring identifiability condition for exact-hf7."""
    if n < 1 or not (0 <= q_num <= 100) or not (0 <= m_censored <= n):
        raise ValueError("Invalid parameters for hf7_identifiable")
    max_touched_index = ((n - 1) * q_num + 99) // 100
    return max_touched_index < n - m_censored


def bessel_popoviciu_bound(n: int, value_range: float) -> float:
    """Parity-tight Bessel-corrected Popoviciu upper bound on sample SD for n >= 2."""
    if n < 2:
        raise ValueError(f"Sample SD requires n >= 2, got {n}")
    if not math.isfinite(value_range) or value_range < 0.0:
        raise ValueError(f"Expected finite value_range >= 0, got {value_range}")
    factor = math.sqrt(n / (n - 1)) if n % 2 == 0 else math.sqrt((n + 1) / n)
    return (value_range / 2.0) * factor


def sample_sd(xs: list[float]) -> float:
    """Bessel-corrected sample standard deviation (ddof=1)."""
    n = len(xs)
    mean = sum(xs) / n
    var = sum((x - mean) ** 2 for x in xs) / (n - 1)
    return math.sqrt(var)


def binomial_upper_tail(k: int, n: int, p: float) -> float:
    """Exact P(Bin(n, p) >= k) computed in pure stdlib."""
    return sum(math.comb(n, i) * (p ** i) * ((1.0 - p) ** (n - i)) for i in range(k, n + 1))


def clopper_pearson_lower_one_sided(k: int, n: int, alpha: float = 0.05) -> float:
    """Exact one-sided (1 - alpha) Clopper-Pearson lower bound on Bernoulli probability pi.

    Solves P(Bin(n, pi_LB) >= k) = alpha for pi_LB in (0, 1).
    """
    if not (0 <= k <= n) or n < 1:
        raise ValueError(f"Expected 0 <= k <= n and n >= 1, got k={k}, n={n}")
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"Expected 0 < alpha < 1, got alpha={alpha}")
    if k == 0:
        return 0.0
    if k == n:
        return alpha ** (1.0 / n)
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if binomial_upper_tail(k, n, mid) < alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


STATES = ("agrees", "insufficient", "disagrees")


def combine_all(states: list[str]) -> str:
    """Three-state conjunction: disagrees > insufficient > agrees."""
    if not states:
        raise ValueError("Empty state list")
    if "disagrees" in states:
        return "disagrees"
    if "insufficient" in states:
        return "insufficient"
    return "agrees"


def combine_any(states: list[str]) -> str:
    """Three-state disjunction: agrees > insufficient > disagrees."""
    if not states:
        raise ValueError("Empty state list")
    if "agrees" in states:
        return "agrees"
    if "insufficient" in states:
        return "insufficient"
    return "disagrees"


def negate_state(state: str) -> str:
    """Kleene K3 negation swapping agrees and disagrees while fixing insufficient."""
    if state == "agrees":
        return "disagrees"
    if state == "disagrees":
        return "agrees"
    if state == "insufficient":
        return "insufficient"
    raise ValueError(f"Unknown state: {state}")


def average_ranks(xs: list[float]) -> list[float]:
    """1-based average-tie ranks."""
    indexed = sorted(enumerate(xs), key=lambda kv: kv[1])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for t in range(i, j + 1):
            ranks[indexed[t][0]] = avg_rank
        i = j + 1
    return ranks


def spearman_rank(xs: list[float], ys: list[float]) -> float | None:
    """Spearman rank correlation returning None on zero-variance vectors (never 1.0)."""
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("Expected equal-length vectors with length >= 2")
    rx = average_ranks(xs)
    ry = average_ranks(ys)
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = sum((a - mx) ** 2 for a in rx)
    dy = sum((b - my) ** 2 for b in ry)
    den = math.sqrt(dx * dy)
    if den == 0.0:
        return None
    return num / den


def verify_attainability_table() -> None:
    expected = [
        # (N, p_min_0, p_min_1, max_holm_0, max_holm_1, median_cov_pct, cp_lb_k_eq_n)
        (5, Fraction(1, 16), Fraction(1, 8), 0, 0, 93.75, 0.5493),
        (6, Fraction(1, 32), Fraction(1, 16), 1, 0, 96.88, 0.6070),
        (7, Fraction(1, 64), Fraction(1, 32), 3, 1, 98.44, 0.6518),
        (8, Fraction(1, 128), Fraction(1, 64), 6, 3, 99.22, 0.6877),
        (9, Fraction(1, 256), Fraction(1, 128), 12, 6, 99.61, 0.7169),
        (10, Fraction(1, 512), Fraction(1, 256), 25, 12, 99.80, 0.7411),
    ]
    for n, p0, p1, m0, m1, cov_pct, cp_lb in expected:
        assert p_min_exact(n, 0) == p0, f"N={n} p_min(0) mismatch"
        assert p_min_exact(n, 1) == p1, f"N={n} p_min(1) mismatch"
        assert max_holm_m(p0) == m0, f"N={n} max Holm(0) mismatch"
        assert max_holm_m(p1) == m1, f"N={n} max Holm(1) mismatch"
        # Exact binomial median sign-CI coverage: 1 - 2 * 2^(-N) = 1 - 2^(1-N)
        exact_cov = float(Fraction(1) - p0) * 100.0
        assert round(exact_cov, 2) == cov_pct, f"N={n} median cov mismatch: {exact_cov}"
        actual_cp = clopper_pearson_lower_one_sided(n, n, 0.05)
        assert round(actual_cp, 4) == cp_lb, f"N={n} CP LB mismatch: {actual_cp}"
        # Verify exact binomial tail probability at pi_LB equals alpha = 0.05.
        assert abs(binomial_upper_tail(n, n, actual_cp) - 0.05) < 1e-12

    # Verify N=6 with 1 zero tie has exact p_min = 4/64 = 0.0625.
    assert exact_sign_flip_pvalue([Fraction(x) for x in [0, 1, 2, 3, 4, 5]]) == Fraction(4, 64)
    # Verify N=7 with 1 zero tie has exact p_min = 4/128 = 0.03125 (fails Holm m=3: 3 * 4/128 = 0.09375).
    p7_tie = exact_sign_flip_pvalue([Fraction(x) for x in [0, 1, 2, 3, 4, 5, 6]])
    assert p7_tie == Fraction(4, 128)
    assert holm_bonferroni([p7_tie, p7_tie, p7_tie])[0] == Fraction(12, 128) > Fraction(1, 20)
    # Verify N=8 with 1 zero tie has exact p_min = 4/256 = 0.015625 (passes Holm m=3: 3 * 4/256 = 0.046875).
    p8_tie = exact_sign_flip_pvalue([Fraction(x) for x in [0, 1, 2, 3, 4, 5, 6, 7]])
    assert p8_tie == Fraction(4, 256)
    assert holm_bonferroni([p8_tie, p8_tie, p8_tie])[0] == Fraction(12, 256) <= Fraction(1, 20)
    print("[PASS] N=5..10 attainability table, zero-tie floors, and Holm-Bonferroni checks")


def verify_unit_invariance_and_inversion_ci() -> None:
    # Unit invariance: seconds vs milliseconds yield bit-for-bit identical exact Fraction p-values.
    d_sec = [Fraction(s) for s in ["0.01", "0.02", "0.03", "0.05", "0.08", "0.13", "0.21"]]
    d_ms = [d * 1000 for d in d_sec]
    assert exact_sign_flip_pvalue(d_sec) == exact_sign_flip_pvalue(d_ms) == Fraction(1, 64)

    # N=5 unbounded proof: even all-positive monotone differences give p_min = 0.0625 > 0.05.
    d5 = [Fraction(x) for x in [1, 2, 3, 4, 5]]
    assert exact_sign_flip_pvalue(d5) == Fraction(1, 16)
    assert exact_subset_mean_ci(d5) is None
    ci5 = exact_inversion_ci_analysis(d5)
    assert ci5["unbounded"] is True and ci5["hull"] is None

    # Subset-Mean Contiguity Theorem verification across skewed, tied, negative, equal, and monotone cases.
    # For N=6 (alpha=0.05), k_alpha = floor(32/20) = 1 -> CI is always [min(d), max(d)].
    test_cases = [
        [Fraction(x) for x in [0, 0, 0, 0, 1, 100]],
        [Fraction(x) for x in [0, 0, 0, 0, 0, 0]],
        [Fraction(x) for x in [-10, 0, 0, 1, 2, 100]],
        [Fraction(x) for x in [1, 2, 3, 4, 5, 6, 7]],
        [Fraction(x) for x in [0, 0, 0, 1, 1, 1, 1000]],
        [Fraction(x) for x in [-50, -50, 0, 1, 2, 3, 100]],
    ]
    eps = Fraction(1, 1000)
    for case in test_cases:
        n_case = len(case)
        closed = exact_subset_mean_ci(case)
        assert closed is not None
        lo, hi = closed
        if n_case == 6:
            assert lo == min(case) and hi == max(case), f"N=6 CI must be [min, max], got {closed}"
        # Cross-check against full critical-point root scan (defensive contiguity check).
        full = exact_inversion_ci_analysis(case)
        assert full["unbounded"] is False
        assert full["contiguous"] is True, f"Expected contiguous CI for {case}, got {full}"
        assert full["hull"] == closed, f"Closed form {closed} != root scan {full['hull']} for {case}"
        # Boundary verification: inclusive endpoints accepted, epsilon outside rejected.
        assert exact_sign_flip_pvalue(case, lo) > Fraction(1, 20)
        assert exact_sign_flip_pvalue(case, hi) > Fraction(1, 20)
        assert exact_sign_flip_pvalue(case, lo - eps) <= Fraction(1, 20)
        assert exact_sign_flip_pvalue(case, hi + eps) <= Fraction(1, 20)

    # Confirm concrete N=7 closed-form bounds for [1, 2, 3, 4, 5, 6, 7]: k_alpha = floor(64/20) = 3.
    # Smallest 3 subset means: {1}->1, {1,2}->3/2, {2}->2; largest 3: {6}->6, {6,7}->13/2, {7}->7.
    d7 = [Fraction(x) for x in [1, 2, 3, 4, 5, 6, 7]]
    lo7, hi7 = exact_subset_mean_ci(d7) or (Fraction(0), Fraction(0))
    assert (lo7, hi7) == (Fraction(2, 1), Fraction(6, 1)), f"Unexpected N=7 CI: {(lo7, hi7)}"

    # Verify N=7 with skewed outlier [0, 0, 0, 1, 1, 1, 1000] yields [0, 1001/2].
    d7_skew = [Fraction(x) for x in [0, 0, 0, 1, 1, 1, 1000]]
    lo7s, hi7s = exact_subset_mean_ci(d7_skew) or (Fraction(0), Fraction(0))
    assert (lo7s, hi7s) == (Fraction(0), Fraction(1001, 2)), f"Unexpected N=7 skewed CI: {(lo7s, hi7s)}"

    # Exact Holm-Bonferroni monotonicity & clamping check.
    adj = holm_bonferroni([Fraction(1, 100), Fraction(2, 100), Fraction(4, 100), Fraction(1, 2)])
    assert adj == [Fraction(4, 100), Fraction(6, 100), Fraction(8, 100), Fraction(1, 2)]
    adj_clamp = holm_bonferroni([Fraction(1, 100), Fraction(2, 100), Fraction(4, 100), Fraction(1, 2), Fraction(9, 10)])
    assert adj_clamp == [Fraction(5, 100), Fraction(8, 100), Fraction(12, 100), Fraction(1, 1), Fraction(1, 1)]
    print(
        "[PASS] Exact Fraction sign-flip, N=5 unbounded, and Subset-Mean Contiguity Theorem "
        f"({len(test_cases)} cases; N=7 [1..7]->[{lo7}, {hi7}], skewed->[{lo7s}, {hi7s}])"
    )


def verify_hf7_and_censoring() -> None:
    # Exact integer short-circuit: n=21, q=95 -> h_num=1900, k=19, r=0 must not touch x[20]=+inf.
    xs_21 = [float(i) for i in range(20)] + [math.inf]
    assert hf7_identifiable(21, 95, 1) is True
    assert exact_hf7_quantile(xs_21, 95) == 19.0
    assert hf7_identifiable(21, 99, 1) is False

    # Boundary trap: n=20, q=95, m_censored=1 -> h_num=1805, floor((19*95+99)/100)=19 == 20-1 -> NOT identifiable.
    assert hf7_identifiable(20, 95, 1) is False
    xs_20 = [float(i) for i in range(19)] + [math.inf]
    try:
        exact_hf7_quantile(xs_20, 95)
        raise AssertionError("Expected ValueError for censored r > 0 endpoint (n=20, q=95, m=1)")
    except ValueError:
        pass
    # r == 0 non-finite short-circuit must also fail closed when the targeted slot itself is +inf.
    assert hf7_identifiable(21, 95, 2) is False
    xs_21_c2 = [float(i) for i in range(19)] + [math.inf, math.inf]
    try:
        exact_hf7_quantile(xs_21_c2, 95)
        raise AssertionError("Expected ValueError for censored r == 0 endpoint (n=21, q=95, m=2)")
    except ValueError:
        pass
    # Check float trap explicitly: IEEE-754 (1 - 0.95) = 0.0500000000000000444... > 1/20 = 0.05.
    float_trap = (1 / 20) < (1.0 - 0.95)
    assert float_trap is True, "Expected IEEE-754 float trap where 1/20 < 1.0 - 0.95"

    # Additional censoring boundary: n=100, q=99, m_censored=1 -> unidentifiable; n=101 -> identifiable.
    assert hf7_identifiable(100, 99, 1) is False
    assert hf7_identifiable(101, 99, 1) is True
    xs_101 = [float(i) for i in range(100)] + [math.inf]
    assert exact_hf7_quantile(xs_101, 99) == 99.0

    # Ordinary HF-7 linear interpolation check: [10, 20, 30, 40], p25=17.5, p75=32.5, IQR=15.0.
    vals = [10.0, 20.0, 30.0, 40.0]
    p25 = exact_hf7_quantile(vals, 25)
    p75 = exact_hf7_quantile(vals, 75)
    assert abs(p25 - 17.5) < 1e-12
    assert abs(p75 - 32.5) < 1e-12
    assert abs((p75 - p25) - 15.0) < 1e-12
    print("[PASS] exact-hf7 integer short-circuit, n=20/21 IEEE-754 censoring trap, and IQR checks")


def verify_bessel_popoviciu() -> None:
    # Even n: exact attainment with n/2 zeros and n/2 ones (range R = 1).
    for n in (2, 4, 6, 8, 10, 12):
        vec = [0.0] * (n // 2) + [1.0] * (n // 2)
        s = sample_sd(vec)
        bound = bessel_popoviciu_bound(n, 1.0)
        assert abs(s - bound) < 1e-12, f"Even n={n}: s={s}, bound={bound}"
        # Population R/2 strictly understates Bessel-corrected SD for all finite even n.
        assert s > 0.5

    # Odd n: exact attainment with (n-1)/2 zeros and (n+1)/2 ones (range R = 1).
    for n in (3, 5, 7, 9, 11):
        vec = [0.0] * ((n - 1) // 2) + [1.0] * ((n + 1) // 2)
        s = sample_sd(vec)
        bound = bessel_popoviciu_bound(n, 1.0)
        assert abs(s - bound) < 1e-12, f"Odd n={n}: s={s}, bound={bound}"
        # Odd bound strictly exceeds population R/2 for n=3 and approaches R/2 from above.
        assert s > 0.5

    # Confirm the even/odd formula holds for arbitrary affine-scaled ranges [a, b].
    a, b = 12.5, 47.5
    vec_scaled = [a] * 3 + [b] * 4
    assert abs(sample_sd(vec_scaled) - bessel_popoviciu_bound(7, b - a)) < 1e-12
    print("[PASS] Parity-tight Bessel-corrected Popoviciu bounds (even n=2..12, odd n=3..11)")


def verify_clopper_pearson() -> None:
    # Boundary cases.
    assert clopper_pearson_lower_one_sided(0, 5, 0.05) == 0.0
    assert abs(clopper_pearson_lower_one_sided(7, 7, 0.05) - 0.05 ** (1.0 / 7.0)) < 1e-12

    # General interior cases (0 < k < n): verify exact binomial upper tail equals alpha.
    for n, k in ((7, 6), (8, 7), (10, 8), (10, 9), (20, 19)):
        lb = clopper_pearson_lower_one_sided(k, n, 0.05)
        tail = binomial_upper_tail(k, n, lb)
        assert abs(tail - 0.05) < 1e-12, f"(k={k}, n={n}): lb={lb}, tail={tail}"
        # Monotonicity in k.
        if k > 0:
            assert lb > clopper_pearson_lower_one_sided(k - 1, n, 0.05)
    print("[PASS] Exact one-sided Clopper-Pearson binomial tail inversion")


def verify_three_state_logic_and_spearman() -> None:
    # Commutativity & associativity over all 27 triples.
    for a, b in itertools.product(STATES, repeat=2):
        assert combine_all([a, b]) == combine_all([b, a])
        assert combine_any([a, b]) == combine_any([b, a])
        # De Morgan duality.
        assert negate_state(combine_all([a, b])) == combine_any([negate_state(a), negate_state(b)])
        assert negate_state(combine_any([a, b])) == combine_all([negate_state(a), negate_state(b)])
    for a, b, c in itertools.product(STATES, repeat=3):
        assert combine_all([combine_all([a, b]), c]) == combine_all([a, combine_all([b, c])])
        assert combine_any([combine_any([a, b]), c]) == combine_any([a, combine_any([b, c])])
        # Distributivity.
        assert combine_all([a, combine_any([b, c])]) == combine_any(
            [combine_all([a, b]), combine_all([a, c])]
        )
        assert combine_any([a, combine_all([b, c])]) == combine_all(
            [combine_any([a, b]), combine_any([a, c])]
        )
    # Absorbing and identity elements.
    for a in STATES:
        assert combine_all([a, "disagrees"]) == "disagrees"
        assert combine_all([a, "agrees"]) == a
        assert combine_any([a, "agrees"]) == "agrees"
        assert combine_any([a, "disagrees"]) == a
        assert negate_state(negate_state(a)) == a

    # Zero-variance Spearman must return None (never 1.0).
    assert spearman_rank([5.0, 5.0, 5.0, 5.0], [1.0, 2.0, 3.0, 4.0]) is None
    assert spearman_rank([1.0, 2.0, 3.0, 4.0], [2.0, 2.0, 2.0, 2.0]) is None
    assert spearman_rank([3.0, 3.0, 3.0], [3.0, 3.0, 3.0]) is None
    # Non-degenerate monotone vectors still give +1.0 and -1.0.
    assert abs((spearman_rank([10.0, 20.0, 30.0, 40.0], [1.0, 2.0, 5.0, 9.0]) or 0.0) - 1.0) < 1e-12
    assert abs((spearman_rank([10.0, 20.0, 30.0, 40.0], [9.0, 5.0, 2.0, 1.0]) or 0.0) + 1.0) < 1e-12
    print("[PASS] Three-state predicate algebra (Kleene K3 laws) and zero-variance Spearman None")


def main() -> int:
    verify_attainability_table()
    verify_unit_invariance_and_inversion_ci()
    verify_hf7_and_censoring()
    verify_bessel_popoviciu()
    verify_clopper_pearson()
    verify_three_state_logic_and_spearman()
    print("RESULT PASS M01 verify.py: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
