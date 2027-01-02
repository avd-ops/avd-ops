#!/usr/bin/env python3
"""Standalone pure-stdlib verifier for M05 (Remote Display Protocol Physics & UX Math).

MIT License (see ../../LICENSE and ../LICENSE).
Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.

Usage:
    py -3 math/005-remote-display-protocol-physics-and-ux-math/verify.py
    python3 math/005-remote-display-protocol-physics-and-ux-math/verify.py
"""

from __future__ import annotations

import itertools
import math
import sys
from fractions import Fraction

# Physical constants (exact SI c; representative SMF-28-class silica group index near 1310 nm).
C_KM_PER_MS = Fraction(299_792_458, 1_000_000)  # exact: 299.792458 km/ms
N_G_SILICA = Fraction(14_677, 10_000)  # nominal near 1310 nm (approx 1.4682 at 1550 nm; not normative in G.652)


def rtt_floor_ms(distance_km: Fraction, stretch: Fraction, n_g: Fraction = N_G_SILICA) -> Fraction:
    """Exact two-way silica-fiber propagation floor in ms."""
    return 2 * stretch * distance_km * n_g / C_KM_PER_MS


def vsync_moments_ms(refresh_hz: int) -> tuple[Fraction, Fraction, Fraction]:
    """(mean, variance, worst_case) in ms for Uniform(0, 1000/f) capture quantization."""
    period = Fraction(1000, refresh_hz)
    mean = period / 2
    var = (period * period) / 12
    return mean, var, period


def serialization_ms(size_bytes: int, rate_bps: int) -> Fraction:
    """Exact serialization delay in ms for size_bytes on a link of rate_bps."""
    return Fraction(size_bytes * 8 * 1000, rate_bps)


def bdp_bytes(rate_bps: int, rtt_ms: Fraction) -> Fraction:
    """Exact bandwidth-delay product in bytes."""
    return Fraction(rate_bps, 8) * (rtt_ms / 1000)


def mathis_tcp_mbps(mss_bytes: int, rtt_ms: int, loss_p: float, c_const: float) -> float:
    """Mathis et al. (1997) steady-state TCP throughput ceiling in Mbps."""
    if mss_bytes <= 0 or rtt_ms <= 0 or not (0.0 < loss_p <= 1.0) or c_const <= 0.0:
        raise ValueError("Invalid Mathis parameters: require mss,rtt,c > 0 and 0 < loss_p <= 1")
    rtt_s = rtt_ms / 1000.0
    bps = (mss_bytes * 8.0 / rtt_s) * (c_const / math.sqrt(loss_p))
    return bps / 1_000_000.0


def iid_frame_stall_prob(k_packets: int, p: Fraction) -> Fraction:
    """Exact i.i.d. HoL stall probability 1 - (1 - p)^k for a k-packet frame."""
    return Fraction(1) - (Fraction(1) - p) ** k_packets


def ge_stationary(p_gb: Fraction, p_bg: Fraction) -> tuple[Fraction, Fraction]:
    """Exact stationary distribution (pi_G, pi_B) of 2-state Gilbert-Elliott chain."""
    denom = p_gb + p_bg
    if denom == 0:
        raise ValueError("Gilbert-Elliott transition probabilities cannot both be zero")
    return p_bg / denom, p_gb / denom


def ge_clean_prob_matrix(
    k_packets: int,
    p_gb: Fraction,
    p_bg: Fraction,
    h_g: Fraction,
    h_b: Fraction,
) -> Fraction:
    """Exact P(0 losses in k consecutive packets) via row-vector Markov propagation."""
    if k_packets < 0:
        raise ValueError("k_packets must be non-negative")
    if k_packets == 0:
        return Fraction(1)
    pi_g, pi_b = ge_stationary(p_gb, p_bg)
    w_g = pi_g * (1 - h_g)
    w_b = pi_b * (1 - h_b)
    for _ in range(k_packets - 1):
        next_g = (w_g * (1 - p_gb) + w_b * p_bg) * (1 - h_g)
        next_b = (w_g * p_gb + w_b * (1 - p_bg)) * (1 - h_b)
        w_g, w_b = next_g, next_b
    return w_g + w_b


def ge_clean_prob_bruteforce(
    k_packets: int,
    p_gb: Fraction,
    p_bg: Fraction,
    h_g: Fraction,
    h_b: Fraction,
) -> Fraction:
    """Brute-force enumeration over all 2^k state trajectories (cross-check)."""
    if k_packets < 0:
        raise ValueError("k_packets must be non-negative")
    if k_packets == 0:
        return Fraction(1)
    pi_g, pi_b = ge_stationary(p_gb, p_bg)
    trans = ((1 - p_gb, p_gb), (p_bg, 1 - p_bg))
    surv = (1 - h_g, 1 - h_b)
    pi = (pi_g, pi_b)
    total = Fraction(0)
    for path in itertools.product((0, 1), repeat=k_packets):
        prob = pi[path[0]] * surv[path[0]]
        for idx in range(1, k_packets):
            prob *= trans[path[idx - 1]][path[idx]] * surv[path[idx]]
        total += prob
    return total


def iid_fec_fail_prob(n_total: int, k_data: int, p: Fraction) -> Fraction:
    """Exact probability that > (n - k) packets are lost in an (n, k) MDS block (i.i.d.)."""
    max_loss = n_total - k_data
    total = Fraction(0)
    q = Fraction(1) - p
    for j in range(max_loss + 1, n_total + 1):
        total += Fraction(math.comb(n_total, j)) * (p**j) * (q ** (n_total - j))
    return total


def ge_loss_count_dist(
    n_total: int,
    p_gb: Fraction,
    p_bg: Fraction,
    h_g: Fraction,
    h_b: Fraction,
) -> list[Fraction]:
    """Exact PMF of total losses in n consecutive packets on a Gilbert-Elliott channel."""
    if n_total < 0:
        raise ValueError("n_total must be non-negative")
    if n_total == 0:
        return [Fraction(1)]
    pi_g, pi_b = ge_stationary(p_gb, p_bg)
    # dp[losses] = (prob ending in G, prob ending in B)
    dp: dict[int, tuple[Fraction, Fraction]] = {
        0: (pi_g * (1 - h_g), pi_b * (1 - h_b)),
        1: (pi_g * h_g, pi_b * h_b),
    }
    for _ in range(1, n_total):
        nxt: dict[int, tuple[Fraction, Fraction]] = {}
        for losses, (pg, pb) in dp.items():
            in_g = pg * (1 - p_gb) + pb * p_bg
            in_b = pg * p_gb + pb * (1 - p_bg)
            # survive
            og, ob = nxt.get(losses, (Fraction(0), Fraction(0)))
            nxt[losses] = (og + in_g * (1 - h_g), ob + in_b * (1 - h_b))
            # lose
            lg, lb = nxt.get(losses + 1, (Fraction(0), Fraction(0)))
            nxt[losses + 1] = (lg + in_g * h_g, lb + in_b * h_b)
        dp = nxt
    pmf = [sum(dp.get(j, (Fraction(0), Fraction(0))), Fraction(0)) for j in range(n_total + 1)]
    assert sum(pmf, Fraction(0)) == Fraction(1)
    return pmf


def ge_fec_fail_prob(
    n_total: int,
    k_data: int,
    p_gb: Fraction,
    p_bg: Fraction,
    h_g: Fraction,
    h_b: Fraction,
) -> Fraction:
    """Exact unrecoverable probability for (n, k) MDS FEC on Gilbert-Elliott channel."""
    pmf = ge_loss_count_dist(n_total, p_gb, p_bg, h_g, h_b)
    max_loss = n_total - k_data
    return sum(pmf[max_loss + 1 :], Fraction(0))


def cadence_sequence(f_src: int, f_dst: int) -> list[int]:
    """Exact rational hold-frame cadence over one minimal cycle."""
    period = f_src // math.gcd(f_src, f_dst)
    return [((k + 1) * f_dst) // f_src - (k * f_dst) // f_src for k in range(period)]


def classify_avd_graphics(
    e2e_ms: float,
    drop_pct: float,
    fps: float,
    min_e2e_ms: float | None = None,
) -> tuple[str, str, str]:
    """Exact WVDConnectionGraphicsDataPreview classifier from Microsoft Learn.

    Note: Learn defines Okay E2E delay as "all frames in a single second take between
    150 ms and 300 ms", leaving mixed seconds (min < 150 ms <= max <= 300 ms) unspecified,
    and omits exact fps == 15 from both "< 15" and "> 15" drop-rate rows.
    """
    low_e2e = e2e_ms if min_e2e_ms is None else min_e2e_ms
    if e2e_ms > 300.0:
        e2e_band = "Bad"
    elif low_e2e >= 150.0:
        e2e_band = "Okay"
    elif e2e_ms >= 150.0:
        e2e_band = "UnspecifiedMixedSecond"
    else:
        e2e_band = "Good"

    if fps < 15.0:
        if drop_pct > 15.0:
            drop_band = "Bad"
        elif drop_pct >= 10.0:
            drop_band = "Okay"
        else:
            drop_band = "Good"
    elif fps > 15.0:
        if drop_pct > 50.0:
            drop_band = "Bad"
        elif drop_pct >= 20.0:
            drop_band = "Okay"
        else:
            drop_band = "Good"
    else:
        drop_band = "UnspecifiedAtExact15Fps"

    rank = {"Good": 0, "Okay": 1, "Bad": 2}
    if e2e_band == "Bad" or drop_band == "Bad":
        overall = "Bad"
    elif e2e_band == "UnspecifiedMixedSecond":
        overall = "UnspecifiedMixedSecond"
    elif drop_band == "UnspecifiedAtExact15Fps":
        overall = "UnspecifiedAtExact15Fps"
    else:
        overall = e2e_band if rank[e2e_band] >= rank[drop_band] else drop_band
    return e2e_band, drop_band, overall


def verify_section_1_m2p() -> None:
    v_fiber = C_KM_PER_MS / N_G_SILICA
    assert abs(float(v_fiber) - 204.25999) < 1e-4
    # One-way delay per km in microseconds
    owd_us_per_km = Fraction(1000) / v_fiber
    assert abs(float(owd_us_per_km) - 4.89572) < 1e-4

    print("[§1] M2P & Silica-Fiber Propagation Floor (SMF-28-class nominal n_g = 1.4677 near 1310 nm)")
    print(f"     v_fiber = {float(v_fiber):.4f} km/ms ({float(owd_us_per_km):.4f} us/km one-way)")
    for d in (100, 500, 1500, 4000, 6000):
        r1 = float(rtt_floor_ms(Fraction(d), Fraction(1)))
        r135 = float(rtt_floor_ms(Fraction(d), Fraction(135, 100)))
        r15 = float(rtt_floor_ms(Fraction(d), Fraction(15, 10)))
        print(f"     D={d:4d} km: sigma=1.0 -> {r1:6.2f} ms | 1.35 -> {r135:6.2f} ms | 1.5 -> {r15:6.2f} ms")
        assert r1 < r135 < r15

    # Exact cross-check at D = 4000 km, sigma = 1.35
    r_4000 = rtt_floor_ms(Fraction(4000), Fraction(135, 100))
    assert abs(float(r_4000) - 52.87) < 0.01

    # Vsync capture quantization moments
    for f in (30, 60, 120):
        mean, var, worst = vsync_moments_ms(f)
        assert mean == Fraction(500, f)
        assert worst == Fraction(1000, f)
        assert var == (worst * worst) / 12
        print(f"     vsync {f:3d} Hz: mean={float(mean):5.2f} ms, sd={math.sqrt(float(var)):4.2f} ms, max={float(worst):5.2f} ms")

    # Serialization delay sanity check (1500 B L3 IP payload; Ethernet wire frame adds 18-38 B)
    for mbps in (1, 10, 100):
        s_ms = serialization_ms(1500, mbps * 1_000_000)
        assert s_ms == Fraction(12, mbps)
    print(f"     ser(1500 B L3 payload): 1 Mbps={float(serialization_ms(1500, 1_000_000)):.2f} ms, 10 Mbps={float(serialization_ms(1500, 10_000_000)):.2f} ms, 100 Mbps={float(serialization_ms(1500, 100_000_000)):.2f} ms")


def verify_section_2_transport() -> None:
    print("[§2] BDP, Mathis TCP Ceiling, HoL Blocking, Gilbert-Elliott, and (n, k) FEC")
    # BDP checks
    for rate_mbps in (10, 50, 100):
        for rtt in (20, 50, 100, 150):
            b = bdp_bytes(rate_mbps * 1_000_000, Fraction(rtt))
            assert b == Fraction(rate_mbps * rtt * 1000, 8)
    bdp_100_50 = bdp_bytes(100_000_000, Fraction(50))
    assert bdp_100_50 == Fraction(625_000)
    assert math.ceil(bdp_100_50 / 1460) == 429
    print(f"     BDP(100 Mbps, 50 ms) = {int(bdp_100_50)} B = {math.ceil(bdp_100_50 / 1460)} MSS(1460) pkts")

    # Mathis et al. (1997) Table 1 TCP ceiling constants (b=1 vs b=2 delayed ACK; periodic vs random)
    c_per_b1 = math.sqrt(1.5)
    c_per_b2 = 0.87
    c_rnd_b1 = 1.31
    c_rnd_b2 = 0.93
    assert abs(Fraction(1360, 1460) - Fraction(68, 73)) == 0
    for rtt in (20, 50, 100, 150):
        vals = [mathis_tcp_mbps(1460, rtt, p, c_per_b1) for p in (0.001, 0.005, 0.01, 0.02)]
        print(f"     Mathis(1460B, periodic b=1) RTT={rtt:3d} ms: p=0.1%:{vals[0]:5.2f} | 0.5%:{vals[1]:5.2f} | 1%:{vals[2]:5.2f} | 2%:{vals[3]:5.2f} Mbps")
    m_per_b1 = mathis_tcp_mbps(1460, 50, 0.01, c_per_b1)
    m_per_b2 = mathis_tcp_mbps(1460, 50, 0.01, c_per_b2)
    m_rnd_b1 = mathis_tcp_mbps(1460, 50, 0.01, c_rnd_b1)
    m_rnd_b2 = mathis_tcp_mbps(1460, 50, 0.01, c_rnd_b2)
    m_tun = mathis_tcp_mbps(1360, 50, 0.01, c_per_b1)
    assert m_per_b2 < m_rnd_b2 < m_per_b1 < m_rnd_b1
    assert abs(m_tun / m_per_b1 - 1360 / 1460) < 1e-12
    print(
        f"     RTT=50ms, p=1%: per(b=1)={m_per_b1:.2f} | per(b=2,0.87)={m_per_b2:.2f} | "
        f"rnd(b=1,1.31)={m_rnd_b1:.2f} | rnd(b=2,0.93)={m_rnd_b2:.2f} | tunnel(1360B,per b=1)={m_tun:.2f} Mbps"
    )

    # Exact i.i.d. HoL stall probabilities
    for k in (1, 5, 10, 20):
        row = [float(iid_frame_stall_prob(k, p)) * 100.0 for p in (Fraction(1, 1000), Fraction(5, 1000), Fraction(1, 100), Fraction(2, 100))]
        print(f"     i.i.d. P_stall(k={k:2d}): 0.1%:{row[0]:5.2f}% | 0.5%:{row[1]:5.2f}% | 1%:{row[2]:5.2f}% | 2%:{row[3]:5.2f}%")

    # Gilbert-Elliott Burst-Correlation Paradox at matched p_bar = 1%
    p_bar = Fraction(1, 100)
    # L_B = 4: p_bg = 1/4, p_gb = 1/396 -> pi_B = 1/100
    p_bg_4, p_gb_4 = Fraction(1, 4), Fraction(1, 396)
    pi_g4, pi_b4 = ge_stationary(p_gb_4, p_bg_4)
    assert pi_g4 == Fraction(99, 100) and pi_b4 == p_bar
    assert pi_g4 * (1 - p_gb_4) + pi_b4 * p_bg_4 == pi_g4
    assert pi_g4 * p_gb_4 + pi_b4 * (1 - p_bg_4) == pi_b4

    # L_B = 10: p_bg = 1/10, p_gb = 1/990 -> pi_B = 1/100
    p_bg_10, p_gb_10 = Fraction(1, 10), Fraction(1, 990)
    pi_g10, pi_b10 = ge_stationary(p_gb_10, p_bg_10)
    assert pi_g10 == Fraction(99, 100) and pi_b10 == p_bar

    # Cross-check matrix propagation vs brute-force 2^10 enumeration
    clean_mat = ge_clean_prob_matrix(10, p_gb_4, p_bg_4, Fraction(0), Fraction(1))
    clean_bf = ge_clean_prob_bruteforce(10, p_gb_4, p_bg_4, Fraction(0), Fraction(1))
    assert clean_mat == clean_bf
    stall_ge4 = Fraction(1) - clean_mat
    stall_ge10 = Fraction(1) - ge_clean_prob_matrix(10, p_gb_10, p_bg_10, Fraction(0), Fraction(1))
    stall_iid = iid_frame_stall_prob(10, p_bar)
    # Paradox: bursty loss produces strictly LOWER per-frame stall rate than i.i.d.!
    assert stall_ge10 < stall_ge4 < stall_iid
    # Closed-form check for classic Gilbert (h_G=0, h_B=1): P_clean(k) = pi_G * (1 - p_gb)^(k-1)
    assert clean_mat == pi_g4 * (1 - p_gb_4) ** 9
    assert (1 - stall_ge10) == pi_g10 * (1 - p_gb_10) ** 9
    print(f"     Burst paradox (k=10, p_bar=1%): i.i.d.={float(stall_iid)*100:.4f}% > GE(L_B=4)={float(stall_ge4)*100:.4f}% > GE(L_B=10)={float(stall_ge10)*100:.4f}%")

    # Cross-check DP loss PMF against brute force for n = 8
    pmf8 = ge_loss_count_dist(8, p_gb_4, p_bg_4, Fraction(0), Fraction(1))
    assert pmf8[0] == ge_clean_prob_bruteforce(8, p_gb_4, p_bg_4, Fraction(0), Fraction(1))
    bf_counts = [Fraction(0)] * 9
    for path in itertools.product((0, 1), repeat=8):
        prob = (pi_g4 if path[0] == 0 else pi_b4)
        trans = ((1 - p_gb_4, p_gb_4), (p_bg_4, 1 - p_bg_4))
        for idx in range(1, 8):
            prob *= trans[path[idx - 1]][path[idx]]
        bf_counts[sum(path)] += prob
    assert pmf8 == bf_counts

    # (n, k) MDS / Reed-Solomon FEC table (i.i.d.)
    for n_tot in (10, 11, 12, 13):
        ov = (n_tot - 10) * 10
        row = [float(iid_fec_fail_prob(n_tot, 10, p)) * 100.0 for p in (Fraction(5, 1000), Fraction(1, 100), Fraction(2, 100), Fraction(5, 100))]
        print(f"     RS({n_tot},10) [{ov:2d}% ov] i.i.d.: 0.5%:{row[0]:7.4f}% | 1%:{row[1]:7.4f}% | 2%:{row[2]:7.4f}% | 5%:{row[3]:7.4f}%")

    # Compare RS(12, 10) at matched p_bar = 1%: i.i.d. vs integer L_B in [2, 100].
    # Strict unimodality verified over all integers L_B in [2, 100] with argmax L_B = 4
    # (89.11x worse than i.i.d.), tapering toward rare-outage floor p_bar = 1% as L_B -> inf.
    fec_iid = iid_fec_fail_prob(12, 10, p_bar)
    fec_by_lb: dict[int, Fraction] = {}
    for lb in range(2, 101):
        p_bg_lb = Fraction(1, lb)
        p_gb_lb = p_bar * p_bg_lb / (1 - p_bar)
        fec_by_lb[lb] = ge_fec_fail_prob(12, 10, p_gb_lb, p_bg_lb, Fraction(0), Fraction(1))
        assert fec_by_lb[lb] > p_bar
    fec_ge4 = fec_by_lb[4]
    fec_ge10 = fec_by_lb[10]
    assert all(fec_by_lb[lb] < fec_by_lb[lb + 1] for lb in range(2, 4))
    assert all(fec_by_lb[lb] > fec_by_lb[lb + 1] for lb in range(4, 100))
    assert max(fec_by_lb, key=lambda k: fec_by_lb[k]) == 4
    assert fec_iid < fec_by_lb[50] < fec_ge10 < fec_ge4
    ratio_4 = float(fec_ge4 / fec_iid)
    ratio_10 = float(fec_ge10 / fec_iid)
    assert round(ratio_4, 2) == 89.11
    assert round(ratio_10, 2) == 74.82
    assert ge_clean_prob_matrix(0, p_gb_4, p_bg_4, Fraction(0), Fraction(1)) == Fraction(1)
    assert ge_clean_prob_bruteforce(0, p_gb_4, p_bg_4, Fraction(0), Fraction(1)) == Fraction(1)
    assert ge_loss_count_dist(0, p_gb_4, p_bg_4, Fraction(0), Fraction(1)) == [Fraction(1)]
    print(f"     RS(12,10) @ p_bar=1%: i.i.d.={float(fec_iid)*100:.4f}% | GE(L_B=4)={float(fec_ge4)*100:.4f}% ({ratio_4:.2f}x worse, unimodal int peak 2..100) | GE(L_B=10)={float(fec_ge10)*100:.4f}% ({ratio_10:.2f}x worse) | GE(L_B=50)={float(fec_by_lb[50])*100:.4f}%")

    # Mean consecutive loss run length given currently in a loss
    mean_run_iid = Fraction(1) / (1 - p_bar)
    mean_run_ge4 = Fraction(1) / p_bg_4
    mean_run_ge10 = Fraction(1) / p_bg_10
    print(f"     Mean loss run length: i.i.d.={float(mean_run_iid):.4f}, GE(L_B=4)={float(mean_run_ge4):.1f}, GE(L_B=10)={float(mean_run_ge10):.1f}")


def verify_section_3_codec() -> None:
    print("[§3] Framebuffer Bitrates, Chroma Subsampling, and I-Frame Burst Spikes")
    modes = (
        ("1080p30", 1920, 1080, 30),
        ("1080p60", 1920, 1080, 60),
        ("1440p60", 2560, 1440, 60),
        ("4K60", 3840, 2160, 60),
    )
    for label, w, h, f in modes:
        bps = w * h * 24 * f
        gbps = bps / 1_000_000_000.0
        ratio_5 = bps / 5_000_000.0
        ratio_10 = bps / 10_000_000.0
        print(f"     {label:7s}: {bps:12d} bps ({gbps:6.3f} Gbps) | @5Mbps={ratio_5:6.0f}x | @10Mbps={ratio_10:6.0f}x")
    assert 1920 * 1080 * 24 * 60 == 2_985_984_000
    assert 3840 * 2160 * 24 * 60 == 11_943_936_000

    # Chroma sample ratios per pixel (2x2 luma block = 4 luma samples)
    s_444 = Fraction(4 + 4 + 4, 4)
    s_422 = Fraction(4 + 2 + 2, 4)
    s_420 = Fraction(4 + 1 + 1, 4)
    assert s_444 == Fraction(3, 1)
    assert s_422 == Fraction(2, 1)
    assert s_420 == Fraction(3, 2)
    assert s_420 / s_444 == Fraction(1, 2)
    assert s_422 / s_444 == Fraction(2, 3)
    # Chroma-only spatial reduction
    assert Fraction(1 + 1, 4 + 4) == Fraction(1, 4)
    print(f"     samples/px: 4:4:4={s_444}, 4:2:2={s_422}, 4:2:0={s_420} (ratio vs 4:4:4: {s_420/s_444}, chroma-only: 1/4)")

    # I-frame burst serialization spike: R_bar = 4 Mbps, f = 30 fps
    r_bar = 4_000_000
    fps = 30
    for gamma in (1, 5, 10, 15):
        frame_bytes = Fraction(gamma * r_bar, 8 * fps)
        spikes = [float(Fraction(gamma * r_bar * 1000, fps * c_mbps * 1_000_000)) for c_mbps in (10, 25, 100)]
        print(f"     gamma={gamma:2d} ({float(frame_bytes)/1000:6.1f} kB): 10Mbps={spikes[0]:6.2f} ms | 25Mbps={spikes[1]:5.2f} ms | 100Mbps={spikes[2]:4.2f} ms")
    assert Fraction(10 * 4_000_000 * 1000, 30 * 10_000_000) == Fraction(400, 3)
    assert Fraction(1 * 4_000_000 * 1000, 30 * 10_000_000) == Fraction(40, 3)


def verify_section_4_ux() -> None:
    print("[§4] Control-Loop Phase Margin, Rational Cadence Judder, and Jitter-Buffer Pareto")
    # Unity-gain delayed integrator phase margin: L(jw) = (w_c / jw) * exp(-j w tau)
    for phi_deg, phi_rad in ((30, math.pi / 6), (45, math.pi / 4)):
        vals = []
        for wc in (3.0, 4.0, 5.0):
            tau_max_ms = ((math.pi / 2 - phi_rad) / wc) * 1000.0
            # Verify phase margin directly
            pm_deg = math.degrees(math.pi / 2 - wc * (tau_max_ms / 1000.0))
            assert abs(pm_deg - phi_deg) < 1e-9
            vals.append(tau_max_ms)
        print(f"     tau_max (phi_m={phi_deg} deg): wc=3:{vals[0]:5.1f} ms | wc=4:{vals[1]:5.1f} ms | wc=5:{vals[2]:5.1f} ms")

    # Frame drop jump 1/f -> 2/f
    for f in (30, 60, 120):
        assert Fraction(2000, f) == 2 * Fraction(1000, f)

    # Rational cadence hold-frame sequence
    expected_patterns = {
        (30, 60): [2],
        (60, 120): [2],
        (24, 60): [2, 3],
        (30, 144): [4, 5, 5, 5, 5],
        (60, 144): [2, 2, 3, 2, 3],
    }
    for (fs, fd), expected in expected_patterns.items():
        seq = cadence_sequence(fs, fd)
        assert seq == expected, f"({fs},{fd}): got {seq}, expected {expected}"
        mean_hold = Fraction(sum(seq), len(seq))
        assert mean_hold == Fraction(fd, fs)
        var_hold = sum((Fraction(x) - mean_hold) ** 2 for x in seq) / len(seq)
        assert (var_hold == 0) == (fd % fs == 0)
        print(f"     cadence {fs:2d}->{fd:3d} Hz: cycle={seq}, mean={float(mean_hold):.2f}, var={float(var_hold):.4f}")

    # Jitter-buffer Pareto curve: X ~ Exp(1/mu_J), P(X > b) = exp(-b / mu_J)
    for mu in (5.0, 10.0, 20.0):
        pts = []
        for eps in (0.10, 0.05, 0.01, 0.001):
            b = mu * math.log(1.0 / eps)
            assert abs(math.exp(-b / mu) - eps) < 1e-12
            pts.append(b)
        print(f"     jitter Exp(mu={mu:4.1f} ms): 10%:{pts[0]:5.2f} | 5%:{pts[1]:5.2f} | 1%:{pts[2]:5.2f} | 0.1%:{pts[3]:6.2f} ms")


def verify_section_5_telemetry() -> None:
    print("[§5] AVD WVDConnectionGraphicsDataPreview Classifier & Selection Bias")
    # Spot checks including exact discontinuity at 15 fps and mixed-second gap
    assert classify_avd_graphics(100, 12, 10) == ("Good", "Okay", "Okay")
    assert classify_avd_graphics(100, 16, 10) == ("Good", "Bad", "Bad")
    assert classify_avd_graphics(100, 12, 30) == ("Good", "Good", "Good")
    assert classify_avd_graphics(100, 16, 30) == ("Good", "Good", "Good")
    assert classify_avd_graphics(100, 20, 30) == ("Good", "Okay", "Okay")
    assert classify_avd_graphics(100, 51, 30) == ("Good", "Bad", "Bad")
    assert classify_avd_graphics(100, 15, 15) == ("Good", "UnspecifiedAtExact15Fps", "UnspecifiedAtExact15Fps")
    assert classify_avd_graphics(500, 0, 15) == ("Bad", "UnspecifiedAtExact15Fps", "Bad")
    assert classify_avd_graphics(150, 0, 30) == ("Okay", "Good", "Okay")
    assert classify_avd_graphics(300, 0, 30) == ("Okay", "Good", "Okay")
    assert classify_avd_graphics(200, 0, 30, min_e2e_ms=120) == ("UnspecifiedMixedSecond", "Good", "UnspecifiedMixedSecond")
    assert classify_avd_graphics(301, 0, 30, min_e2e_ms=120) == ("Bad", "Good", "Bad")
    assert classify_avd_graphics(301, 0, 30) == ("Bad", "Good", "Bad")

    # Exact selection-bias witness (Good intervals omitted)
    w_good, w_okay, w_bad = Fraction(85, 100), Fraction(12, 100), Fraction(3, 100)
    e_good, e_okay, e_bad = Fraction(60), Fraction(180), Fraction(360)
    assert w_good + w_okay + w_bad == Fraction(1)
    true_mean = w_good * e_good + w_okay * e_okay + w_bad * e_bad
    logged_prob = w_okay + w_bad
    logged_mean = (w_okay * e_okay + w_bad * e_bad) / logged_prob
    assert logged_mean > true_mean
    bias_ratio = logged_mean / true_mean
    print(f"     selection bias: true E[E]={float(true_mean):.2f} ms vs logged E[E|Okay|Bad]={float(logged_mean):.2f} ms ({float(bias_ratio):.2f}x upward bias)")
    assert true_mean == Fraction(834, 10)
    assert logged_mean == Fraction(216)

    # General theorem check: for any mu_G < mu_L and p_G in (0, 1), mu_L - (p_G*mu_G + (1-p_G)*mu_L) = p_G*(mu_L - mu_G) > 0
    for p_g in (Fraction(1, 10), Fraction(1, 2), Fraction(99, 100)):
        mu_g, mu_l = Fraction(80), Fraction(200)
        mu_all = p_g * mu_g + (1 - p_g) * mu_l
        assert mu_l - mu_all == p_g * (mu_l - mu_g) > 0


def main() -> int:
    verify_section_1_m2p()
    verify_section_2_transport()
    verify_section_3_codec()
    verify_section_4_ux()
    verify_section_5_telemetry()
    print("OK: all M05 exact identities, bounds, witnesses, and tables verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
