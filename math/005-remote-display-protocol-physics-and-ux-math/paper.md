# M05 — Remote Display Protocol Physics and UX Perception Math

- **ID:** `M05`
- **Track:** Foundational
- **Verification tier:** `verified-numeric` (see [`verify.py`](verify.py); Lean 4 slot in [`lean/README.md`](lean/README.md))
- **Published:** `2027-01-02`
- **License:** Prose, proofs, derivations, and tables under [CC BY-SA 4.0](../LICENSE); `verify.py` and code snippets under [MIT](../../LICENSE).
- **Source specs:** [`docs/avd-benchmark-v2-spec.md`](../../docs/avd-benchmark-v2-spec.md), [`docs/avd-insights-diagnostics-spec.md`](../../docs/avd-insights-diagnostics-spec.md), and [`docs/linecheck-spec.md`](../../docs/linecheck-spec.md) (companion blog posts: [Part 4](../../docs/blog/2027-01-02-math-of-avd-operations-remote-protocol-physics-and-ux.md) and [Remote Display Protocols Landscape](../../docs/blog/2027-01-02-remote-display-protocols-landscape.md)).

> Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
> Every exact identity, Markov propagation table, burst-loss witness, cadence cycle, jitter-buffer inversion, and telemetry selection-bias bound in this note is verified offline by pure-stdlib [`verify.py`](verify.py). Empirical HCI/ITU-T/Microsoft thresholds are cited explicitly and kept separate from exact mathematical statements. Numeric verification establishes internal consistency; it does not substitute for empirical WAN capture traces or Lean 4 formal proof checking.

## Abstract

Debates comparing remote display (remote KVM) protocols—Microsoft Direct Stream (formerly RDP), Citrix HDX/ICA, Amazon DCV, and Omnissa Blast Extreme—often reduce complex transport, encoding, and human-perception trade-offs to single-number averages such as "mean FPS" or "ping RTT." This note derives the core physical, transport, encoding, and perception bounds governing those stacks:

1. **Motion-to-photon (M2P) pipeline & silica-fiber propagation floor:** Exact two-way propagation bounds for a nominal SMF-28-class silica group index ($n_g = 1.4677$ near 1310 nm), capture/vsync quantization moments, L3 payload serialization delay, and the separation between one-way display delay and closed-loop input delay.
2. **TCP fallback & loss-channel physics:** Bandwidth-Delay Product (BDP), the Mathis et al. (1997) TCP Reno-style congestion-avoidance ceiling (applies when sessions run over or fall back to TCP, not UDP transports directly; includes tunnel MSS shrinkage), exact i.i.d. head-of-line (HoL) stall probabilities, a **2-state Gilbert–Elliott burst-loss model** proving the **Burst-Correlation Paradox**, and exact $(n, k)$ MDS / Reed–Solomon FEC recovery showing a **non-monotonic failure peak** at intermediate burst length ($89.11\times$ worse than i.i.d. for `RS(12, 10)` at $\bar{p} = 1\%, L_B = 4$).
3. **Framebuffer bitrates, chroma subsampling, and I-frame burst queueing:** Exact uncompressed RGB24 rates, rational sample-per-pixel ratios for `4:4:4`, `4:2:2`, and `4:2:0`, and unpaced keyframe serialization spikes.
4. **UX perception, closed-loop stability, cadence judder, and jitter-buffer Pareto curves:** Local-cursor two-loop separation, delayed-integrator phase-margin ceilings, rational hold-frame pulldown sequences (zero variance iff $f_s \mid f_d$), and exact shifted-exponential jitter-buffer inversion.
5. **AVD telemetry classification & selection bias:** Formalization of Microsoft's `WVDConnectionGraphicsDataPreview` piecewise bands (including exact $15\text{ fps}$, mixed-second, and worst-frame caveats) and a proof that omitting `Good` intervals strictly biases logged averages upward.

---

## 1. Motion-to-Photon (M2P) Pipeline & Physical Propagation Floor

Every pixel-streaming protocol moves information through two coupled budgets: **one-way display delivery** $\tau_{\text{E2E}}$ (corresponding to server-capture-to-client-render `EndToEndDelayInMs` in AVD telemetry) and **closed-loop input-to-photon** $\tau_{\text{M2P}}$ (user keystroke or pointer action until the resulting remote update lights the client screen):

$$\tau_{\text{E2E}} = \tau_{\text{vsync}} + \tau_{\text{enc}} + \tau_{\text{ser}} + \frac{\text{RTT}}{2} + \tau_{\text{jbuf}} + \tau_{\text{dec}} + \tau_{\text{scan}}$$

$$\tau_{\text{M2P}} = \tau_{\text{input}} + \tau_{\text{app}} + \tau_{\text{vsync}} + \tau_{\text{enc}} + \tau_{\text{ser}} + \text{RTT} + \tau_{\text{jbuf}} + \tau_{\text{dec}} + \tau_{\text{scan}}$$

where $\tau_{\text{input}}$ is client input polling/OS delay, $\tau_{\text{app}}$ is remote application compute/render time, $\tau_{\text{vsync}}$ is frame-capture phase quantization, $\tau_{\text{enc}}$ and $\tau_{\text{dec}}$ are encoder and decoder pipeline times, $\tau_{\text{ser}}$ is downlink frame serialization delay, $\tau_{\text{jbuf}}$ is receiver de-jitter buffering, and $\tau_{\text{scan}}$ is display scan-out. *(Here $\text{RTT}$ denotes pure two-way propagation plus fixed forwarding delay on a symmetric path so $\tau_{\text{ser}}$ is not double-counted; uplink input-event serialization is negligible. Empirical ping RTTs already include probe serialization and queueing.)*

### 1.1 Silica-Fiber Propagation Floor (SMF-28-Class Nominal)

Define the exact SI speed of light in vacuum $c = 299{,}792.458\text{ km/s} = \frac{299{,}792{,}458}{1{,}000{,}000}\text{ km/ms}$. While ITU-T G.652 defines single-mode fiber geometry and dispersion/attenuation classes rather than a single normative group index, representative SMF-28-class silica fiber uses $n_g \approx 1.4677$ near 1310 nm (and $\approx 1.4682$ near 1550 nm). Adopting $n_g = 1.4677$ as our working nominal yields guided propagation speed:

$$v_f = \frac{c}{n_g} = \frac{299.792458}{1.4677} \approx 204.2600\text{ km/ms} \qquad (4.8957\ \mu\text{s/km one-way})$$

For great-circle endpoint separation $D$ (km) and terrestrial/submarine fiber routing stretch factor $\sigma \ge 1$ (typical WAN fiber paths exhibit $\sigma \in [1.3, 1.5]$), the irreducible round-trip propagation floor is:

$$\text{RTT}_{\min}(D, \sigma) = \frac{2 \sigma D n_g}{c}$$

| Great-circle $D$ (km) | Direct fiber ($\sigma = 1.0$) | Typical fiber ($\sigma = 1.35$) | Detour/peering ($\sigma = 1.5$) |
|---:|---:|---:|---:|
| 100 | 0.98 ms | 1.32 ms | 1.47 ms |
| 500 | 4.90 ms | 6.61 ms | 7.34 ms |
| 1,500 | 14.69 ms | 19.83 ms | 22.03 ms |
| 4,000 | 39.17 ms | 52.87 ms | 58.75 ms |
| 6,000 | 58.75 ms | 79.31 ms | 88.12 ms |

*Interpretation:* A 4,000 km transcontinental session cannot beat $52.87\text{ ms}$ RTT at $\sigma = 1.35$ through any codec, GPU, or UDP transport tuning—every protocol fights the same refractive index.

### 1.2 Capture Quantization and Serialization

When asynchronous application updates arrive with uniform phase across a fixed capture cadence of $f$ Hz ($\tau_{\text{vsync}} \sim \operatorname{Uniform}(0, 1000/f)\text{ ms}$):

$$\mathbb{E}[\tau_{\text{vsync}}] = \frac{500}{f}\text{ ms}, \qquad \operatorname{SD}(\tau_{\text{vsync}}) = \frac{1000}{f\sqrt{12}}\text{ ms}, \qquad \max \tau_{\text{vsync}} = \frac{1000}{f}\text{ ms}$$

| Capture rate $f$ | Mean $\tau_{\text{vsync}}$ | SD $\tau_{\text{vsync}}$ | Worst-case $\tau_{\text{vsync}}$ |
|---:|---:|---:|---:|
| 30 Hz | 16.67 ms | 9.62 ms | 33.33 ms |
| 60 Hz | 8.33 ms | 4.81 ms | 16.67 ms |
| 120 Hz | 4.17 ms | 2.41 ms | 8.33 ms |

Serialization of a $B$-byte L3 payload onto a bottleneck link of rate $R$ (bps) adds $\tau_{\text{ser}} = \frac{8000 B}{R}\text{ ms}$ (Ethernet framing adds 18 B without VLAN, or 38 B counting preamble, SFD, and IPG). For a single $1{,}500$-byte L3 IP packet, $\tau_{\text{ser}}$ is $12.00\text{ ms}$ at $1\text{ Mbps}$, $1.20\text{ ms}$ at $10\text{ Mbps}$, and $0.12\text{ ms}$ at $100\text{ Mbps}$.

---

## 2. Transport Physics: BDP, TCP Ceiling, Burst Loss, and FEC

### 2.1 Bandwidth-Delay Product (BDP)

To saturate a path of rate $R$ (bps) and round-trip time $\text{RTT}$ (ms), the sender must keep $\text{BDP} = \frac{R}{8} \cdot \frac{\text{RTT}}{1000}$ bytes in flight unacknowledged. At $R = 100\text{ Mbps}$ and $\text{RTT} = 50\text{ ms}$:

$$\text{BDP} = 625{,}000\text{ B} \quad \Longrightarrow \quad \left\lceil \frac{625{,}000}{1460} \right\rceil = 429\text{ TCP segments (MSS = 1,460 B payload; }429 \times 1{,}460 = 626{,}340\text{ B)}$$

### 2.2 Mathis TCP Ceiling & Tunnel MSS Shrinkage

Under light-to-moderate packet loss without frequent retransmission timeouts (RTOs), Mathis, Semke, Mahdavi, and Ott (1997) give the steady-state TCP Reno-style congestion-avoidance model (applicable when display traffic runs over or falls back to TCP, not directly to UDP-based URCP, EDT, QUIC, or BEAT):

$$\text{BW}_{\text{TCP}} \le \frac{\text{MSS} \cdot 8}{\text{RTT}_s} \cdot \frac{C}{\sqrt{p}}, \qquad \text{RTT}_s = \frac{\text{RTT (ms)}}{1000}$$

where Mathis et al. (1997, Table 1) tabulate $C$ across both loss mechanism and ACK strategy:

- **Periodic loss, every packet ($b = 1$):** $C = \sqrt{3/2} \approx 1.2247$.
- **Periodic loss, delayed ACK ($b = 2$):** $C \approx 0.87$.
- **Random loss, every packet ($b = 1$):** $C \approx 1.31$.
- **Random loss, delayed ACK ($b = 2$):** $C \approx 0.93$.

| RTT (ms) | $p = 0.1\%$ | $p = 0.5\%$ | $p = 1.0\%$ | $p = 2.0\%$ |
|---:|---:|---:|---:|---:|
| 20 | 22.62 Mbps | 10.12 Mbps | 7.15 Mbps | 5.06 Mbps |
| 50 | 9.05 Mbps | 4.05 Mbps | 2.86 Mbps | 2.02 Mbps |
| 100 | 4.52 Mbps | 2.02 Mbps | 1.43 Mbps | 1.01 Mbps |
| 150 | 3.02 Mbps | 1.35 Mbps | 0.95 Mbps | 0.67 Mbps |

*(Table evaluated at $\text{MSS} = 1{,}460\text{ B}$ and periodic loss $b = 1$, $C = \sqrt{3/2}$.)* At $\text{RTT} = 50\text{ ms}, p = 1\%$, comparing all four Table 1 regimes gives **$2.86\text{ Mbps}$** (periodic, $b = 1$), **$2.03\text{ Mbps}$** (periodic, delayed ACK $b = 2$), **$3.06\text{ Mbps}$** (random, $b = 1$), and **$2.17\text{ Mbps}$** (random, delayed ACK $b = 2$): the drop from $2.86$ to $2.17\text{ Mbps}$ is driven by delayed ACKs ($b = 2$), not random loss alone. Encapsulating traffic inside a VPN/proxy tunnel that trims MSS from $1{,}460\text{ B}$ to $1{,}360\text{ B}$ multiplies every ceiling by the exact ratio $1360/1460 = 68/73 \approx 0.9315$ ($2.86 \to 2.67\text{ Mbps}$, a $6.85\%$ drop before counting encryption overhead). At higher loss rates where RTOs dominate, Padhye et al. (1998) show throughput collapses steeply below the Mathis bound.

### 2.3 Head-of-Line (HoL) Blocking: i.i.d. Frame Stall Probability

A single reliable ordered TCP stream blocks delivery of every subsequent packet whenever any earlier packet is lost. If a frame spans $k$ packets under independent packet loss $p$:

$$P_{\text{stall}}^{\text{i.i.d.}}(k, p) = 1 - (1 - p)^k$$

| Frame packets $k$ | $p = 0.1\%$ | $p = 0.5\%$ | $p = 1.0\%$ | $p = 2.0\%$ |
|---:|---:|---:|---:|---:|
| 1 | 0.10% | 0.50% | 1.00% | 2.00% |
| 5 | 0.50% | 2.48% | 4.90% | 9.61% |
| 10 | 1.00% | 4.89% | 9.56% | 18.29% |
| 20 | 1.98% | 9.54% | 18.21% | 33.24% |

At just $p = 1\%$ packet loss, a $20$-packet keyframe stalls **$18.21\%$** of the time—roughly once every $5.5$ frames—forcing a full retransmission RTT pause over ordered TCP.

### 2.4 Gilbert–Elliott Burst Loss & the Burst-Correlation Paradox

Real Wi-Fi, cellular, and congested WAN queues drop packets in **bursts**, not independently. The 2-state Gilbert–Elliott Markov chain (Gilbert 1960; Elliott 1963) models states $\{G, B\}$ with transition matrix $T = \begin{pmatrix} 1 - p_{GB} & p_{GB} \\ p_{BG} & 1 - p_{BG} \end{pmatrix}$ and conditional loss probabilities $(h_G, h_B)$. Its exact stationary distribution, mean loss rate, and mean state-$B$ sojourn length (equal to consecutive loss-run length when $h_G = 0, h_B = 1$) are:

$$\pi_G = \frac{p_{BG}}{p_{GB} + p_{BG}}, \qquad \pi_B = \frac{p_{GB}}{p_{GB} + p_{BG}}, \qquad \bar{p} = \pi_G h_G + \pi_B h_B, \qquad L_B = \frac{1}{p_{BG}}$$

The exact probability that $k$ consecutive packets all arrive intact is:

$$P_{\text{clean}}(k) = \pi^\top M_{\text{ok}}^{k-1} v_{\text{ok}}, \qquad M_{\text{ok}} = \operatorname{diag}(1 - h_G, 1 - h_B)\, T, \qquad v_{\text{ok}} = (1 - h_G, 1 - h_B)^\top$$

For the classic Gilbert specialization $(h_G, h_B) = (0, 1)$, this simplifies to the closed form $P_{\text{clean}}^{\text{GE}}(k) = (1 - \bar{p})(1 - p_{GB})^{k-1}$.

**Proposition 2.1 (Burst-Correlation Paradox).** Fix $\bar{p} \in (0, 1)$ and $k \ge 2$. Any positively correlated classic Gilbert channel ($0 < p_{BG} < 1 - \bar{p}$) satisfies $p_{GB} = \frac{\bar{p}\, p_{BG}}{1 - \bar{p}} < \bar{p}$, and therefore:

$$P_{\text{stall}}^{\text{GE}}(k) = 1 - (1 - \bar{p})(1 - p_{GB})^{k-1} < 1 - (1 - \bar{p})^k = P_{\text{stall}}^{\text{i.i.d.}}(k)$$

*Proof.* Since $p_{GB} < \bar{p}$, we have $1 - p_{GB} > 1 - \bar{p} > 0$, so raising to the $(k-1)$-th power and multiplying by $(1 - \bar{p}) > 0$ yields $P_{\text{clean}}^{\text{GE}}(k) > P_{\text{clean}}^{\text{i.i.d.}}(k)$. Subtracting from $1$ proves the claim. $\square$

At matched $\bar{p} = 1\%$ and $k = 10$ packets (`verify.py` cross-checks matrix propagation against brute-force enumeration of all $2^{10} = 1{,}024$ paths):

- **i.i.d. ($\bar{p} = 1\%$):** $P_{\text{stall}} = \mathbf{9.5618\%}$, mean consecutive loss run length $\frac{1}{1 - p} = 1.0101$ packets.
- **GE ($L_B = 4,\ p_{BG} = 1/4,\ p_{GB} = 1/396$):** $P_{\text{stall}} = \mathbf{3.2274\%}$, mean loss run length $4.0$ packets.
- **GE ($L_B = 10,\ p_{BG} = 1/10,\ p_{GB} = 1/990$):** $P_{\text{stall}} = \mathbf{1.8964\%}$, mean loss run length $10.0$ packets.

*Why this matters:* Burstier loss looks "cleaner" on uncoded per-frame stall rate because drops cluster into fewer frames—yet when a burst hits, it wipes out $4$–$10$ consecutive packets and overwhelms short intra-frame error correction.

### 2.5 $(n, k)$ MDS / Reed–Solomon FEC: i.i.d. vs. Burst Non-Monotonicity

Adding $n - k$ parity packets to $k$ data packets via a Maximum Distance Separable (MDS) code such as Reed–Solomon recovers any loss pattern of at most $n - k$ packets at bandwidth overhead $(n - k)/k$. Under i.i.d. loss:

$$P_{\text{fail}}^{\text{i.i.d.}}(n, k, p) = \sum_{j = n - k + 1}^{n} \binom{n}{j} p^j (1 - p)^{n - j}$$

| Code $(n, k)$ | Overhead | $p = 0.5\%$ | $p = 1.0\%$ | $p = 2.0\%$ | $p = 5.0\%$ |
|---|---:|---:|---:|---:|---:|
| `RS(10, 10)` | 0% | 4.8890% | 9.5618% | 18.2927% | 40.1263% |
| `RS(11, 10)` | 10% | 0.1334% | 0.5180% | 1.9513% | 10.1895% |
| `RS(12, 10)` | 20% | 0.0027% | 0.0206% | 0.1537% | 1.9568% |
| `RS(13, 10)` | 30% | 0.0000% | 0.0007% | 0.0099% | 0.3103% |

*(Note: `0.0000%` rounds from exact rational probability $< 5 \times 10^{-7}$, i.e., $< 0.00005\%$. Every $+10\%$ to $+30\%$ FEC parity overhead scales linearly into metered cloud egress and gateway data-processing gigabytes.)*

Under the classic Gilbert specialization $(h_G, h_B) = (0, 1)$ (where $p_{GB} = \frac{\bar{p}\,p_{BG}}{1 - \bar{p}}$ uniquely identifies the chain from $\bar{p}$ and $L_B = 1/p_{BG}$), exact DP over `(state, loss_count)` in `verify.py` (cross-checked against brute-force enumeration at $n = 8$) shows `RS(12, 10)` at matched $\bar{p} = 1\%$ exhibits a **non-monotonic failure peak** across integer burst length $L_B \in [2, 100]$ (strictly unimodal, verified in `verify.py`):

- **i.i.d.:** $0.0206\%$ (1 unrecoverable block in ~4,863).
- **GE ($L_B = 4$, integer peak):** **$1.8323\%$** (**$89.11\times$ worse** than i.i.d., computed from exact unrounded rationals; continuous-$L_B$ peak lies near $L_B \approx 3.8$).
- **GE ($L_B = 10$):** $1.5383\%$ ($74.82\times$ worse than i.i.d., exact unrounded ratio).
- **GE ($L_B = 50$):** $1.1332\%$ (tapering down toward the rare-catastrophic-outage floor $\bar{p} = 1\%$).

That explains why real-time protocols cannot rely blindly on fixed small-block intra-frame FEC: once burst length exceeds the parity budget $n - k$, increasing overhead only slightly leaves catastrophic multi-packet gaps unless packets are interleaved across time (costing latency) or protected with hybrid ARQ/loss-tolerant re-encoding.

### 2.6 TCP-in-TCP Meltdown

Running an outer TCP tunnel (for example, a TCP-based SSL VPN) underneath an inner TCP display stream couples two independent congestion-control and retransmission-timeout (RTO) loops. A single lost packet stalls the inner stream while both layers run separate RTT estimators and exponential backoff; when the inner RTO fires before the outer tunnel delivers its buffered retransmission, the inner sender retransmits *inside* the already-stalled outer queue, amplifying queueing delay and collapsing throughput. This matches Microsoft's published `rdp-shortpath` guidance to prefer UDP-based VPNs over TCP-based VPNs.

---

## 3. Framebuffer Bitrates, Chroma Subsampling, and I-Frame Burst Queueing

### 3.1 Uncompressed RGB24 Bitrates & Required Compression

An uncompressed 24-bit RGB stream ($3$ bytes/pixel) at resolution $W \times H$ and frame rate $f$ demands $R_{\text{raw}} = W \cdot H \cdot 24 \cdot f$ bps:

| Mode | Exact raw bitrate | Raw (Gbps) | Compression ratio @ 5 Mbps | Compression ratio @ 10 Mbps |
|---|---:|---:|---:|---:|
| 1080p30 | 1,492,992,000 bps | 1.493 | $299\times$ | $149\times$ |
| 1080p60 | 2,985,984,000 bps | 2.986 | $597\times$ | $299\times$ |
| 1440p60 | 5,308,416,000 bps | 5.308 | $1,062\times$ | $531\times$ |
| 4K60 | 11,943,936,000 bps | 11.944 | $2,389\times$ | $1,194\times$ |

### 3.2 Exact Chroma Subsampling Ratios (`4:4:4`, `4:2:2`, `4:2:0`)

Over every $2 \times 2$ luma block ($4$ $Y$ samples), chroma subsampling reduces the number of $(C_b, C_r)$ samples as follows:

| Format | $(Y, C_b, C_r)$ per $2 \times 2$ block | Samples / pixel | Ratio vs. `4:4:4` | Chroma spatial density |
|---|---:|---:|---:|---:|
| `4:4:4` | $(4, 4, 4)$ | $3$ | $1$ ($100\%$) | $1$ |
| `4:2:2` | $(4, 2, 2)$ | $2$ | $2/3$ ($66.7\%$) | $1/2$ |
| `4:2:0` | $(4, 1, 1)$ | $3/2$ | $1/2$ ($50.0\%$) | $1/4$ |

`4:2:0` ($2 \times 2$ chroma subsampling) exploits the human visual system's lower spatial sensitivity to chrominance than luminance—cutting raw color-plane samples by $4\times$ (total samples by $2\times$); `4:2:2` subsamples horizontally ($2 \times 1$) only. On synthetic desktop UIs using RGB subpixel antialiasing (ClearType), sharp colored vertical strokes carry high-frequency chroma edges that `4:2:0` blurs into colored fringes. That is why major enterprise VDI/DaaS stacks (Direct Stream, HDX/Thinwire, DCV, Blast Extreme, PCoIP) separate **text/UI regions** (lossless or `4:4:4` codecs) from **video/3D regions** (`4:2:0` temporal video codecs)—avoiding the higher metered egress and gateway data-processing GBs of uniform `4:4:4` or full-screen video encoding on text-heavy desktops. *(Single-stream temporal `4:2:0` tools such as Moonlight, Parsec, or classic RFB/VNC do not perform this region split.)*

### 3.3 I-Frame Burst Serialization Spike

Video encoders alternate large intra-coded keyframes (I-frames, size factor $\gamma \ge 1$ times the **mean** frame size $\bar{R}/f$) with smaller predicted P-frames (which sit below $\bar{R}/f$ whenever $\gamma > 1$ at fixed mean bitrate $\bar{R}$). Enqueueing an unpaced I-frame instantaneously into an empty single-flow link buffer of rate $C$ (neglecting packet/crypto overhead) yields full-frame drain time:

$$\Delta T_I = \frac{\gamma \bar{R}}{f \cdot C}$$

For $\bar{R} = 4\text{ Mbps}$ and $f = 30\text{ fps}$ (mean frame $= 16.67\text{ kB}$ decimal at $\gamma = 1$):

| Frame size factor $\gamma$ | Frame size (kB) | @ 10 Mbps | @ 25 Mbps | @ 100 Mbps |
|---:|---:|---:|---:|---:|
| 1 (avg frame) | 16.7 | 13.33 ms | 5.33 ms | 1.33 ms |
| 5 | 83.3 | 66.67 ms | 26.67 ms | 6.67 ms |
| 10 | 166.7 | **133.33 ms** | 53.33 ms | 13.33 ms |
| 15 | 250.0 | **200.00 ms** | 80.00 ms | 20.00 ms |

An unpaced $\gamma = 10$ I-frame takes **$133.33\text{ ms}$** to drain across a $10\text{ Mbps}$ link—four full frame intervals—which motivates token-bucket packet pacing, gradual intra-refresh, and scene-change rate control in modern remoting stacks.

---

## 4. UX Perception, Control-Loop Stability, Judder, and Jitter-Buffer Pareto

> **Empirical vs. exact boundary:** The perceptual bands cited in this section—Card, Moran & Newell (1983) / Nielsen (1993) (~100 ms instantaneous response threshold), MacKenzie & Ware (1993, ACM CHI '93) delayed Fitts's law target-acquisition degradation (sharp rise in movement time and errors by 225 ms), and ITU-T G.114 (150 ms one-way interactive voice)—are **cited empirical benchmarks**. All algebraic equations and numerical tables below are exact mathematical consequences of the stated models.

### 4.1 Local-Cursor Separation & Closed-Loop Phase Margin

Decoupling pointer drawing onto the local client splits feedback into two loops:
- **Local cursor loop:** $\tau_{\text{cursor}} = \tau_{\text{input}} + \tau_{\text{scan}}$ (typically single-digit milliseconds, avoiding immediate "floaty mouse" nausea).
- **Remote content/control loop:** $\tau_{\text{loop}} = \tau_{\text{M2P}}$ (includes full $\text{RTT} + \tau_{\text{enc}} + \tau_{\text{jbuf}} + \tau_{\text{dec}}$).

For a classic human-operator crossover model approximated as a delayed integrator with crossover frequency $\omega_c$ (rad/s), $L(j\omega) = \frac{\omega_c}{j\omega} e^{-j\omega\tau}$, the phase margin at $\omega = \omega_c$ is $\phi_m = \frac{\pi}{2} - \omega_c \tau$. Solving for the maximum tolerable loop delay $\tau_{\max}$:

$$\tau_{\max}(\omega_c, \phi_m) = \frac{\pi/2 - \phi_m}{\omega_c}$$

| Desired phase margin $\phi_m$ | $\omega_c = 3\text{ rad/s}$ | $\omega_c = 4\text{ rad/s}$ | $\omega_c = 5\text{ rad/s}$ |
|---:|---:|---:|---:|
| $30^\circ$ ($\pi/6$, reduced margin) | 349.1 ms | 261.8 ms | 209.4 ms |
| $45^\circ$ ($\pi/4$, moderate margin) | 261.8 ms | 196.3 ms | 157.1 ms |

*(Stability limit note: sustained oscillation occurs at $\phi_m = 0^\circ$, i.e. $\tau = (\pi/2)/\omega_c = 392.7\text{ ms}$ at $\omega_c = 4\text{ rad/s}$. The empirical 225 ms Fitts's law knee in MacKenzie & Ware 1993 is an analogous discrete-pointing degradation rather than a direct fit to this linear crossover plant.)*

### 4.2 Frame-Pacing Variance & Rational Cadence Judder

Average FPS hides uneven delivery: dropping one frame at $60\text{ Hz}$ doubles the inter-frame interval from $16.67\text{ ms}$ to $33.33\text{ ms}$, while a mismatched source rate $f_s$ displayed on a fixed refresh rate $f_d$ forces repeating frames via the integer hold sequence:

$$\Delta_k = \left\lfloor \frac{(k + 1) f_d}{f_s} \right\rfloor - \left\lfloor \frac{k f_d}{f_s} \right\rfloor, \qquad k \in \{0, \dots, P - 1\}, \qquad P = \frac{f_s}{\gcd(f_s, f_d)}$$

Its mean over one minimal period $P$ equals $f_d / f_s$, and its variance is **identically zero if and only if $f_s \mid f_d$**:

| Source $\to$ Display | Minimal hold cycle $\Delta$ | Mean hold | Variance |
|---|---|---:|---:|
| 30 Hz $\to$ 60 Hz | `[2]` | 2.00 | **0.0000** |
| 60 Hz $\to$ 120 Hz | `[2]` | 2.00 | **0.0000** |
| 24 Hz $\to$ 60 Hz | `[2, 3]` (progressive 2:3 hold; distinct from interlaced 3:2 pulldown) | 2.50 | 0.2500 |
| 30 Hz $\to$ 144 Hz | `[4, 5, 5, 5, 5]` | 4.80 | 0.1600 |
| 60 Hz $\to$ 144 Hz | `[2, 2, 3, 2, 3]` | 2.40 | 0.2400 |

### 4.3 Jitter-Buffer Latency-vs-Drop Pareto Frontier

A de-jitter buffer of depth $b \ge 0$ (ms) adds constant latency $b$ to every frame in exchange for absorbing network delay variations $X \le b$. Under an **unshifted exponential** excess-jitter tail $X \sim \operatorname{Exp}(1/\mu_J)$ ($\mathbb{E}[X] = \mu_J$ ms; a shifted exponential with location $u$ adds $+u$ to $b^*$), the exact late-frame drop probability is $P_{\text{drop}}(b) = e^{-b/\mu_J}$, inverting to the exact Pareto-optimal buffer depth for target drop rate $\epsilon \in (0, 1)$:

$$b^*(\epsilon) = \mu_J \ln\!\left(\frac{1}{\epsilon}\right)$$

| Mean excess jitter $\mu_J$ | $\epsilon = 10\%$ | $\epsilon = 5\%$ | $\epsilon = 1\%$ | $\epsilon = 0.1\%$ |
|---:|---:|---:|---:|---:|
| 5 ms | 11.51 ms | 14.98 ms | 23.03 ms | 34.54 ms |
| 10 ms | 23.03 ms | 29.96 ms | 46.05 ms | 69.08 ms |
| 20 ms | 46.05 ms | 59.91 ms | 92.10 ms | 138.16 ms |

Under this exponential tail, every extra decade of late-drop suppression costs exactly $\mu_J \ln 10 \approx 2.303\,\mu_J$ (already in ms when $\mu_J$ is in ms; heavier or lighter jitter tails scale differently)—explaining why doubling excess jitter on congested Wi-Fi destroys interactivity even when mean RTT stays flat.

---

## 5. AVD Telemetry Bands & Selection-Bias Proof (`WVDConnectionGraphicsDataPreview`)

Per Microsoft Learn (`connection-latency`, checked `2027-01-02`), AVD emits `WVDConnectionGraphicsDataPreview` (diagnostic category `ConnectionGraphicsData`) at most once every two minutes **only** when an interval is `Okay` or `Bad` (never `Good`), using the piecewise classifier:

- **End-to-end delay $E$ (ms):** `Good` ($< 150$), `Okay` ($150$–$300$), `Bad` ($> 300$). Learn records the **highest (worst)** frame delay in the 2-minute interval (not the interval mean), notes that any single frame $> 300\text{ ms}$ in a 1 s window registers `Bad`, and defines `Okay` as *"all frames in a single second take between 150 ms and 300 ms"*—leaving mixed seconds ($\min < 150\text{ ms} \le \max \le 300\text{ ms}$) unspecified. Learn prose also writes *"Poor"* where its summary table writes *"Bad"*.
- **Dropped frames $r$ (%):**
  - Low FPS ($f < 15\text{ fps}$): `Good` ($< 10\%$), `Okay` ($10\%$–$15\%$), `Bad` ($> 15\%$).
  - High FPS ($f > 15\text{ fps}$): `Good` ($< 20\%$), `Okay` ($20\%$–$50\%$), `Bad` ($> 50\%$).
  - *Boundary note:* Exact $f = 15\text{ fps}$ is not strictly covered by either `< 15` or `> 15` in the published table.
- **Metering note (`microsoft-desktopvirtualization-hostpools-logs`):** `WVDConnectionNetworkData`, `WVDConnectionGraphicsDataPreview`, and `WVDMultiLinkAdd` are Analytics-tier-only (no Basic or Auxiliary/Lake Logs) and carry `Costs to export = Yes` for non-Log-Analytics Platform Logs exports; `WVDConnectionGraphicsDataPreview` and `WVDMultiLinkAdd` also do not support ingestion-time DCR transformations.

**Proposition 5.1 (Conditional Selection Bias with Emission Cap).** Partition session intervals into three disjoint classes: unlogged `Good` (mass $p_G$), unlogged non-`Good` suppressed by the 2-minute rate cap (mass $p_U \ge 0$), and emitted `logged` rows (mass $p_L = 1 - p_G - p_U$). Whenever $p_L > 0$, letting $\mu_G, \mu_U, \mu_L$ denote the respective conditional means of $E$:

$$\mathbb{E}[E \mid \text{logged}] - \mathbb{E}[E] = p_G(\mu_L - \mu_G) + p_U(\mu_L - \mu_U)$$

In particular, when $p_U = 0$ (no rate-cap suppression), $0 < p_G < 1$, and $\mu_G < \mu_L$, the gap reduces to $p_G(\mu_L - \mu_G) > 0$. *(Note: $\mu_L > \mu_G$ is a separate assumption—an interval triggered solely by frame drops or a single $>300\text{ ms}$ spike could theoretically carry a low scalar delay.)*

*Witness (`verify.py`).* For a healthy unsuppressed ($p_U = 0$) session spending $85\%$ of intervals in `Good` ($60\text{ ms}$), $12\%$ in `Okay` ($180\text{ ms}$), and $3\%$ in `Bad` ($360\text{ ms}$), the true interval-scalar mean is $\mathbb{E}[E] = 83.40\text{ ms}$, while the logged-only mean is $\mathbb{E}[E \mid \text{logged}] = \mathbf{216.00\text{ ms}}$—a **$2.59\times$ upward bias**. Because `EndToEndDelayInMs` logs the **worst** frame in each 2-minute window rather than the frame mean, the gap relative to a session's true frame-level average is larger still. This backs `ref:avd-connection-latency#graphics-baseline-caveat`: never use `WVDConnectionGraphicsDataPreview` as a baseline mean.

---

## References

- Card, S. K., Moran, T. P., & Newell, A. (1983). *The Psychology of Human-Computer Interaction*. Lawrence Erlbaum.
- Elliott, E. O. (1963). Estimates of error rates for codes on burst-noise channels. *Bell System Technical Journal*, 42(5), 1977–1997.
- Gilbert, E. N. (1960). Capacity of a burst-noise channel. *Bell System Technical Journal*, 39(5), 1253–1265.
- ITU-T Recommendation G.114 (2003). *One-way transmission time* (150 ms interactive voice guideline).
- ITU-T Recommendation G.652. *Characteristics of a single-mode optical fibre and cable*.
- MacKenzie, I. S., & Ware, C. (1993). Lag as a determinant of human performance in interactive systems. *Proc. ACM CHI '93*, 488–493.
- Mathis, M., Semke, J., Mahdavi, J., & Ott, T. (1997). The macroscopic behavior of the TCP congestion avoidance algorithm. *ACM SIGCOMM CCR*, 27(3), 67–82.
- Microsoft Learn. *Analyze connection quality in Azure Virtual Desktop* (`https://learn.microsoft.com/en-us/azure/virtual-desktop/connection-latency`) and *DS Shortpath for Azure Virtual Desktop* (`https://learn.microsoft.com/en-us/azure/virtual-desktop/rdp-shortpath`).
- Nielsen, J. (1993). *Usability Engineering*. Morgan Kaufmann.
- Padhye, J., Firoiu, V., Towsley, D., & Kurose, J. (1998). Modeling TCP throughput: A simple model and its empirical validation. *Proc. ACM SIGCOMM '98*, 303–314.
