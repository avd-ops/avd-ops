---
title: "The Math of AVD Operations, Part 4: Remote Display Protocol Physics and UX Perception"
date: "2027-01-02"
summary: "Deriving and verifying M05: silica-fiber RTT floors, Mathis TCP and Gilbert-Elliott burst-loss paradoxes, non-monotonic Reed-Solomon FEC failure, chroma ratios, cadence judder, jitter-buffer Pareto curves, and AVD telemetry selection bias."
author: "Nick Prignano"
writtenBy: "Gemini"
assistedBy: ["Grok"]
category: "Math"
tags: ["math", "protocols", "latency", "ux", "reproducibility"]
repos: ["avd-ops", "avd-toolkit"]
series: "The Math of AVD Operations"
seriesPart: "4"
mathNote: "math/005-remote-display-protocol-physics-and-ux-math"
mathStatus: "verified-numeric"
standardsRefs: ["ref:avd-connection-latency", "ref:wvdconnectiongraphicsdata-table", "ref:wvdconnectionnetworkdata-table", "ref:graphics-encoding", "ref:rdp-shortpath", "ref:avd-hostpools-logs", "gap:remote-protocols-scope"]
---
# The Math of AVD Operations, Part 4: Remote Display Protocol Physics and UX Perception

Every remote desktop protocol—Direct Stream (RDP), Citrix HDX/ICA, Amazon DCV, and Omnissa Blast Extreme—negotiates the exact same laws of optics, queueing, compression, and human control theory.

In Part 4 of **The Math of AVD Operations**, we publish [`M05`](https://github.com/avd-ops/avd-ops/blob/main/math/005-remote-display-protocol-physics-and-ux-math/paper.md) (`verified-numeric` via pure-stdlib [`verify.py`](https://github.com/avd-ops/avd-ops/blob/main/math/005-remote-display-protocol-physics-and-ux-math/verify.py)). For the vendor-by-vendor architecture, ports, codecs, and sovereign-cloud comparison, read the companion [Remote Display Protocols Landscape](./2027-01-02-remote-display-protocols-landscape.html).

## Plain-language abstract

This note turns remote desktop "feel" into exact physical and mathematical budgets so teams can separate irreducible fiber and packet-loss limits from fixable configuration bugs.

- **What the math does:** Computes exact optical-fiber round-trip floors, TCP throughput ceilings under packet loss and VPN overhead, burst-loss versus error-correction failure rates, uncompressed video and chroma color ratios, keyframe burst spikes, frame-rate judder patterns, jitter-buffer delay trade-offs, and selection bias inside Azure Virtual Desktop graphics logs.
- **Why it matters:** Single averages like "mean FPS" or "ping latency" hide why sessions stutter—for instance, clustered Wi-Fi drops can make short forward error correction nearly ninety times worse than independent drops at the exact same average loss rate, and logging only "Okay" or "Bad" intervals inflates reported delay more than twofold.
- **What it does not replace:** Live network captures and end-user testing on real hardware—exact equations tell you where the physical walls stand, not which firewall or driver is misconfigured in a specific tenant.

## 1. Motion-to-photon budgets and the silica-fiber floor

One-way display delivery (`EndToEndDelayInMs`) pays half the round-trip time, while closed-loop typing or dragging pays the full RTT.

$$\tau_{\text{E2E}} = \tau_{\text{vsync}} + \tau_{\text{enc}} + \tau_{\text{ser}} + \frac{\text{RTT}}{2} + \tau_{\text{jbuf}} + \tau_{\text{dec}} + \tau_{\text{scan}}, \qquad \tau_{\text{M2P}} = \tau_{\text{input}} + \tau_{\text{app}} + \tau_{\text{E2E}} + \frac{\text{RTT}}{2}$$

In representative SMF-28-class silica fiber (working nominal $n_g = 1.4677$ near 1310 nm; $\approx 1.4682$ near 1550 nm—ITU-T G.652 defines fiber classes rather than a single normative $n_g$), light travels at $v_f = c / n_g \approx 204.2600\text{ km/ms}$ ($4.8957\ \mu\text{s/km}$ one-way). For great-circle separation $D$ and routing stretch factor $\sigma \ge 1$, no codec or transport can beat:

$$\text{RTT}_{\min}(D, \sigma) = \frac{2 \sigma D n_g}{c}$$

| Great-circle $D$ (km) | Direct fiber ($\sigma = 1.0$) | Typical fiber ($\sigma = 1.35$) | Detour ($\sigma = 1.5$) |
|---:|---:|---:|---:|
| 500 | 4.90 ms | 6.61 ms | 7.34 ms |
| 1,500 | 14.69 ms | 19.83 ms | 22.03 ms |
| 4,000 | 39.17 ms | 52.87 ms | 58.75 ms |
| 6,000 | 58.75 ms | 79.31 ms | 88.12 ms |

Fixed capture cadence adds uniform phase quantization ($\mathbb{E}[\tau_{\text{vsync}}] = 500/f\text{ ms}$, worst case $1000/f\text{ ms}$: `8.33 ms` mean / `16.67 ms` max at `60 Hz`, vs. `16.67 ms` mean / `33.33 ms` max at `30 Hz`). Link serialization adds $8000 B / R\text{ ms}$ (`1.20 ms` per `1,500`-byte packet at `10 Mbps`).

## 2. Transport physics: Mathis TCP, burst paradox, and non-monotonic FEC

TCP head-of-line blocking collapses throughput under loss, while bursty drops invert naive intuition about both frame stalls and error correction.

Keeping a `100 Mbps`, `50 ms` RTT pipe full requires a bandwidth-delay product of $\text{BDP} = 625{,}000\text{ B}$ (`429` segments of $\text{MSS} = 1{,}460\text{ B}$ payload; `429 × 1,460 = 626,340 B`). Under light-to-moderate loss without frequent timeouts, Mathis et al. (1997) bound steady-state TCP Reno-style throughput (applies on TCP fallback, not UDP transports directly) by:

$$\text{BW}_{\text{TCP}} \le \frac{\text{MSS} \cdot 8}{\text{RTT}_s} \cdot \frac{C}{\sqrt{p}}, \qquad \text{RTT}_s = \frac{\text{RTT (ms)}}{1000}$$

At `RTT = 50 ms`, `p = 1%`, and `MSS = 1,460 B`, Mathis et al. (1997, Table 1) span **`2.86 Mbps`** (periodic loss, $b = 1$ ACK/packet, $C = \sqrt{3/2}$), **`2.03 Mbps`** (periodic, delayed ACK $b = 2$, $C \approx 0.87$), **`3.06 Mbps`** (random, $b = 1$, $C \approx 1.31$), and **`2.17 Mbps`** (random, delayed ACK $b = 2$, $C \approx 0.93$): the `2.86` $\to$ `2.17 Mbps` drop is driven by delayed ACKs, not random loss alone. VPN/tunnel overhead trimming `MSS` to `1,360 B` cuts every ceiling by $68/73 \approx 0.9315$ (`2.86` $\to$ `2.67 Mbps`), and at `RTT = 150 ms`, `p = 2%`, a single periodic $b = 1$ TCP flow caps at roughly **`0.674 Mbps`**.

### The Burst-Correlation Paradox (Gilbert–Elliott vs. i.i.d.)

Clustered drops look "cleaner" on uncoded frame-stall rate than independent loss at the exact same mean rate.

For a $k$-packet frame under independent loss $p$, ordered delivery stalls with probability $P_{\text{stall}}^{\text{i.i.d.}}(k, p) = 1 - (1 - p)^k$ (`9.56%` for $k = 10$, `18.21%` for $k = 20$ at $p = 1\%$). Under a classic 2-state Gilbert burst-loss chain ($h_G = 0, h_B = 1$) with matched average loss $\bar{p} \in (0, 1)$, mean burst length $L_B = 1/p_{BG}$, and positive correlation ($0 < p_{BG} < 1 - \bar{p}$), the clean-frame probability simplifies to:

$$P_{\text{clean}}^{\text{GE}}(k) = (1 - \bar{p})(1 - p_{GB})^{k - 1} > (1 - \bar{p})^k = P_{\text{clean}}^{\text{i.i.d.}}(k) \qquad (k \ge 2)$$

At matched $\bar{p} = 1\%$ and $k = 10$ packets, bursty loss looks *better* on uncoded stall rate—**`3.2274%`** at $L_B = 4$ and **`1.8964%`** at $L_B = 10$, versus **`9.5618%`** for i.i.d.—because losses cluster into fewer frames.

### Why `verify.py` surfaced a non-monotonic `RS(12, 10)` failure peak

Fixed short-block FEC peaks in failure rate at an intermediate burst length before tapering back toward the mean loss floor.

Checking exact Reed–Solomon `(n, k)` MDS block failure probabilities on both channels (where `+10%–30%` parity overhead scales linearly into metered egress/gateway GBs) broke a naive assumption that "longer bursts always strictly increase block failure at fixed $\bar{p}$":

- **i.i.d. ($\bar{p} = 1\%$):** `RS(12, 10)` (20% parity overhead) fails just **`0.0206%`** of the time (~1 in 4,863 blocks).
- **GE ($L_B = 4$, integer peak, unimodal over `2..100`):** Failure jumps to **`1.8323%`** (**`89.11x` worse** than i.i.d., exact unrounded ratio; continuous peak lies near $L_B \approx 3.8$).
- **GE ($L_B = 10$):** Drops slightly to **`1.5383%`** (`74.82x` worse, exact unrounded ratio).
- **GE ($L_B = 50$):** Tapers down to **`1.1332%`**, approaching the rare-catastrophic-outage limit $\bar{p} = 1\%$.

Once average burst length clears the parity budget ($n - k = 2$) by roughly $2\times$, failure peaks—after that, longer bursts hit fewer distinct blocks while still wiping out every block they touch. That is why real-time protocols combine adaptive pacing, loss-tolerant re-encoding, and hybrid ARQ instead of relying on tiny static FEC blocks.

## 3. Framebuffers, chroma ratios, and keyframe burst spikes

Compression ratios sit around `10³×` at `5 Mbps`, and unpaced keyframes turn mean bitrate targets into sharp drain spikes.

Uncompressed 24-bit RGB demands $W \cdot H \cdot 24 \cdot f$ bps: **`2.986 Gbps`** for 1080p60 (`597x` compression at `5 Mbps`) and **`11.944 Gbps`** for 3840×2160 UHD 4K60 (`2,389x` at `5 Mbps`). Chroma subsampling shrinks the color planes (`4:2:2` horizontally $2 \times 1$; `4:2:0` over $2 \times 2$ luma blocks):

| Format | Samples / pixel | Ratio vs. `4:4:4` | Chroma spatial density |
|---|---:|---:|---:|
| `4:4:4` | $3$ | $1$ ($100\%$) | $1$ |
| `4:2:2` | $2$ | $2/3$ ($66.7\%$) | $1/2$ |
| `4:2:0` | $3/2$ | $1/2$ ($50.0\%$) | $1/4$ |

Cutting chrominance density by $4\times$ barely hurts natural video, but blurs single-pixel RGB ClearType text strokes—explaining why mixed-mode text/video classifiers (Direct Stream, Thinwire, DCV, BlastCodec) preserve crisp text without paying `4:4:4` metered egress and gateway data-processing GBs everywhere.

Meanwhile, an unpaced I-frame that is $\gamma$ times larger than the mean frame at bitrate $\bar{R}$ and rate $f$ injects an exact serialization spike $\Delta T_I = \frac{\gamma \bar{R}}{f C}$ on link $C$. At $\bar{R} = 4\text{ Mbps}, f = 30\text{ fps}$, a $\gamma = 10$ keyframe (`166.7 kB`) takes **`133.33 ms`** to drain at `10 Mbps` (ten times a `13.33 ms` average frame)—motivating packet pacing and gradual intra-refresh.

## 4. Control-loop stability, cadence judder, and jitter-buffer Pareto

Decoupling the local cursor protects pointer feel while the remote control loop remains bounded by phase margin, refresh divisibility, and jitter tails.

For a human-operator delayed integrator $L(j\omega) = \frac{\omega_c}{j\omega} e^{-j\omega\tau}$, keeping phase margin $\phi_m$ bounds tolerable loop delay at:

$$\tau_{\max}(\omega_c, \phi_m) = \frac{\pi/2 - \phi_m}{\omega_c}$$

At $\omega_c = 4\text{ rad/s}$, $\tau_{\max}$ is **`261.8 ms`** at a reduced stability margin ($\phi_m = 30^\circ$) and **`196.3 ms`** at a moderate margin ($\phi_m = 45^\circ$); sustained oscillation occurs at $\phi_m = 0^\circ$ (`392.7 ms`). *(Empirical delayed Fitts's law penalties in MacKenzie & Ware 1993 and ITU-T G.114's `150 ms` one-way voice guideline measure different quantities and are cited for context, not fit to this linear plant.)*

On display pacing, mapping source rate $f_s$ onto display rate $f_d$ generates the periodic hold-frame sequence $\Delta_k = \lfloor (k + 1) f_d / f_s \rfloor - \lfloor k f_d / f_s \rfloor$, whose variance is **zero if and only if $f_s \mid f_d$**: `30 → 60 Hz` holds `[2]` (`var = 0`), `24 → 60 Hz` alternates `[2, 3]` (`var = 0.25`), and `30 → 144 Hz` stutters `[4, 5, 5, 5, 5]` (`var = 0.16`).

Finally, under an unshifted exponential excess-jitter tail $X \sim \operatorname{Exp}(1/\mu_J)$ ($\mu_J$ in ms), the Pareto-optimal de-jitter buffer depth for target late-frame drop probability $\epsilon$ is:

$$b^*(\epsilon) = \mu_J \ln\!\left(\frac{1}{\epsilon}\right)$$

Under this tail, every decade of late-drop reduction costs $\mu_J \ln 10 \approx 2.303\,\mu_J$ (`46.05 ms` to reach $\epsilon = 1\%$ when $\mu_J = 10\text{ ms}$, doubling to `92.10 ms` when $\mu_J = 20\text{ ms}$).

## 5. Selection bias in AVD `WVDConnectionGraphicsDataPreview` logs

Omitting `Good` intervals biases logged delay upward when rows reflect unsuppressed non-`Good` intervals with higher delay.

Microsoft Learn ([`connection-latency`](https://learn.microsoft.com/en-us/azure/virtual-desktop/connection-latency)) defines `Good` / `Okay` / `Bad` cutoffs (prose writes *"Poor"* for *"Bad"*) for worst-of-2-minute end-to-end delay (`150 ms` / `300 ms`; `Okay` requires *all* frames in a 1 s window within `150–300 ms`, leaving mixed seconds unspecified) and dropped frames (`10%` / `15%` below `15 fps`, jumping to `20%` / `50%` above `15 fps`; exact `15 fps` unspecified). Partitioning session intervals into `Good` ($p_G$), rate-cap-suppressed non-`Good` ($p_U \ge 0$), and emitted rows ($p_L = 1 - p_G - p_U > 0$):

$$\mathbb{E}[E \mid \text{logged}] - \mathbb{E}[E] = p_G(\mu_L - \mu_G) + p_U(\mu_L - \mu_U)$$

When $p_U = 0$, $0 < p_G < 1$, and $\mu_L > \mu_G$, this simplifies to $p_G(\mu_L - \mu_G) > 0$. For an unsuppressed healthy session spending `85%` of intervals in `Good` (`60 ms`), `12%` in `Okay` (`180 ms`), and `3%` in `Bad` (`360 ms`), the true interval-scalar mean is **`83.40 ms`**, yet logged rows average **`216.00 ms`**—a **`2.59x` upward bias**, amplified further relative to the frame-level mean because `EndToEndDelayInMs` logs the worst frame per 2-minute window. Note also that `WVDConnectionNetworkData`, `WVDConnectionGraphicsDataPreview`, and `WVDMultiLinkAdd` are Analytics-tier-only with `Costs to export = Yes` for non-Log-Analytics Platform Logs exports, and `WVDConnectionGraphicsDataPreview` / `WVDMultiLinkAdd` lack ingestion-time DCR transforms (`microsoft-desktopvirtualization-hostpools-logs`). Use `WVDConnectionGraphicsDataPreview` for incident diagnosis, never as a baseline (`ref:avd-connection-latency#graphics-baseline-caveat`); the exact-`15 fps`, mixed-second, and worst-frame caveats are recorded in `ref:avd-connection-latency#classification-edge-gaps` and `ref:avd-connection-latency#worst-frame-delay-amplification` (`avd-ops/avd-toolkit#54`).

## Reproduce offline

Every number, Markov transition, exact rational ratio, cadence cycle, and telemetry witness in `M05` runs offline with zero third-party packages:

```powershell
git clone https://github.com/avd-ops/avd-ops.git; Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only; python3 math/005-remote-display-protocol-physics-and-ux-math/verify.py
```

Full derivations, proofs, references, and the reserved Lean 4 target lemmas live in [`math/005-remote-display-protocol-physics-and-ux-math/`](https://github.com/avd-ops/avd-ops/tree/main/math/005-remote-display-protocol-physics-and-ux-math) (prose CC BY-SA 4.0; `verify.py` MIT).
