# M02 — Deterministic Design Interrogation as a Dynamic Constraint Satisfaction Problem

- **ID:** `M02`
- **Track:** Foundational
- **Verification tier:** `verified-numeric` (see [`verify.py`](verify.py); Lean 4 slot in [`lean/README.md`](lean/README.md))
- **Published:** `2027-01-01`
- **License:** Prose, proofs, derivations, and tables under [CC BY-SA 4.0](../LICENSE); `verify.py` and code snippets under [MIT](../../LICENSE).
- **Source spec:** [`docs/thesis/T6-deterministic-avd-design-interrogation.md`](../../docs/thesis/T6-deterministic-avd-design-interrogation.md), [`docs/deterministic-design-interrogation-spec.md`](../../docs/deterministic-design-interrogation-spec.md), and Decisions [0061](../../docs/knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md), [0062](../../docs/knowledge/decisions/0062-deterministic-design-interrogation-engine.md), [0065](../../docs/knowledge/decisions/0065-cross-repo-interrogation-integration.md), and [0072](../../docs/knowledge/decisions/0072-enhance-avd-design-engine-front-door.md) (companion blog post: [Part 2](../../docs/blog/2027-01-01-math-of-avd-operations-design-interrogation-csp.md)).

> Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
> Every truth-table law, separation witness, diagnosis invariant, subadditivity bound, and governance boundary in this note is verified offline by pure-stdlib [`verify.py`](verify.py). Numeric verification establishes internal mathematical consistency; it does not substitute for empirical stakeholder trials or Lean 4 formal proof checking.

## Abstract

Unconstrained LLM interviews for Azure Virtual Desktop (AVD) architecture intake fail in predictable ways: they drift across runs, silently coerce `unknown` operational facts into plausible defaults, cite nonexistent policy limits, and cannot execute offline in air-gapped or sovereign environments. Decisions [0061](../../docs/knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md) and [0062](../../docs/knowledge/decisions/0062-deterministic-design-interrogation-engine.md) replace free-form prompting with a zero-LLM Dynamic Constraint Satisfaction Problem (DCSP) solver.

This note formalizes the seven mathematical components of that engine and explicitly reconciles the frozen `T6` calibration simulator with the live `scripts/interrogation/interrogate.py` implementation:

1. Strong Kleene ($K_3$) three-valued evaluation over finite platform domains disjoint from epistemic meta-states (`unknown`, `undecided`), proving monotonicity and definite-value permanence.
2. Acyclic guard-graph stratification, generalized arc consistency (GAC) fixed-point confluence on a finite product lattice, strict completeness separation $K_3 \subsetneq \text{GAC} \subsetneq \text{Sat}$ for uncapped GAC, and **incomparability** between local $K_3$ and arity-capped $\text{GAC}_{a \le 4, M \le 256}$.
3. Minimal conflict extraction (`QuickXPlain`), anti-lexicographic priority diagnosis (`FastDiag`), Reiter hitting-set duality, and a counterexample proving independent single-variable replacements are not jointly sound.
4. Bounded termination via an explicit lexicographic measure and persona-bifurcation depth/leaf bounds.
5. Local-to-global insufficiency under shared additive stamp/storage caps and an exact **Fixed-Floor Subadditivity Theorem** (for single-dimension continuous-GiB Provisioned v1 storage and integer host floors $H_{\min} \ge 1$) decomposing split-pool cost penalties into compute floors and a closed-form zero-storage-penalty threshold.
6. Exact piecewise breakpoints for `wave-00` pilot sizing, fail-closed waiver validity intervals, complementary `<10` cohort suppression, and RFC 8785 JCS UTF-8 canonicalization (keys sorted by UTF-16BE code units).
7. Side-by-side reconciliation of frozen `T6-calibration-sweep.md` metrics against live `constraints.yaml` and `interrogate.py` behavior.

---

## 1. Formal DCSP State Model & Strong Kleene ($K_3$) Monotonicity

Following `T6` §2.2, an interrogation session maintains the finite state tuple

$$\mathcal{M} = (V, D_{\text{std}}, P, B_{\text{bg}}, C_{\text{soft}}, B, Q, \mathcal{T}, A_{\text{soft}}, R_{\text{retired}}, V_{\text{LB}}, \tau, \Phi)$$

partitioned across three observable scopes (`ADR 0061`): $V = V_{\text{est}} \cup V_{\text{sub}} \cup V_{\text{hp}}$ (tenant/identity `est-*`, landing-zone/network `sub-*`, and host-pool/workload `hp-*`). Each variable $v \in V$ ranges over a finite non-empty platform domain $D_{\text{std}}(v)$. Two epistemic meta-states, `unknown` (unobserved technical fact) and `undecided` (deferred governance choice), belong to $E = \{\text{unknown}, \text{undecided}\}$ with $E \cap D_{\text{std}}(v) = \emptyset$.

- **Background assertions ($B_{\text{bg}}$):** Immutable hard constraints (`infeasible` or `ineligible`, plus observed `C11` estate facts).
- **Soft tension rules ($C_{\text{soft}}$):** Non-blocking `tension` rules evaluated into active advisories $A_{\text{soft}}$.
- **Relaxable user assertions ($C_{\text{user}} = [C_{\text{prior}}, C_{\text{confirmed}}]$):** Derived from prior profile $P$ and confirmed stakeholder answers, ordered least-preferred first so diagnosis relaxes defeasible priors before confirmed commitments.
- **Guard-gated probes ($Q$):** Each question $q = \langle V_q, \text{text}, g_q, \text{options}, \text{citations} \rangle$ is suppressed iff $g_q$ evaluates to $\mathbf{F}$ and stays eligible for $g_q \in \{\mathbf{T}, \mathbf{U}\}$.

To evaluate predicates without coercing `unknown` or `undecided` into defaults, both meta-states map to the Kleene truth value $\mathbf{U}$ (while preserving their exact tag in blocker metadata). Atomic relational predicates (`=`, `!=`, `in`, `>=`, etc.) are strict—returning $\mathbf{U}$ if any referenced operand is missing or in $E$. Compound connectives use **Strong Kleene ($K_3$)** semantics:

- $\neg \mathbf{T} = \mathbf{F}$, $\neg \mathbf{F} = \mathbf{T}$, $\neg \mathbf{U} = \mathbf{U}$;
- $\mathbf{F} \land x = x \land \mathbf{F} = \mathbf{F}$, $\mathbf{T} \land \mathbf{T} = \mathbf{T}$, else $\mathbf{U}$;
- $\mathbf{T} \lor x = x \lor \mathbf{T} = \mathbf{T}$, $\mathbf{F} \lor \mathbf{F} = \mathbf{F}$, else $\mathbf{U}$;
- $x \to y \equiv (\neg x) \lor y$ (hence $\mathbf{F} \to \mathbf{U} = \mathbf{T}$ and $\mathbf{U} \to \mathbf{T} = \mathbf{T}$).

### Theorem 1.1 (Information-Order Monotonicity & Determinacy)

Define the Kleene information partial order $\sqsubseteq$ on $\{\mathbf{F}, \mathbf{U}, \mathbf{T}\}$ by $\mathbf{U} \sqsubseteq \mathbf{F}$, $\mathbf{U} \sqsubseteq \mathbf{T}$, and reflexivity. Then:

1. Every strict atomic predicate and every $K_3$ formula $\varphi$ built from $\{\neg, \land, \lor, \to\}$ is $\sqsubseteq$-monotone: if a partial assignment $\rho_1$ is refined to $\rho_2$ by replacing any subset of missing/`unknown`/`undecided` variables with values in $D_{\text{std}}$, then $\llbracket \varphi \rrbracket_{K_3}(\rho_1) \sqsubseteq \llbracket \varphi \rrbracket_{K_3}(\rho_2)$.
2. **Determinacy (definite-value permanence):** Whenever $\llbracket \varphi \rrbracket_{K_3}(\rho_1) \in \{\mathbf{F}, \mathbf{T}\}$, every refinement $\rho_2$ satisfies $\llbracket \varphi \rrbracket_{K_3}(\rho_2) = \llbracket \varphi \rrbracket_{K_3}(\rho_1)$. In particular, once a question guard evaluates to $\mathbf{F}$ it stays permanently suppressed under monotonic additions, and once a forbidden-state rule evaluates to $\mathbf{F}$ it can never fire under refinement.

*Proof.* Atomic predicates yield $\mathbf{U}$ when any operand is outside $D_{\text{std}}$ and exact classical $\{\mathbf{F}, \mathbf{T}\}$ otherwise; since $\mathbf{U}$ is the least element under $\sqsubseteq$, every refinement satisfies $\mathbf{U} \sqsubseteq \llbracket a \rrbracket(\rho_2)$, and classical values cannot change once all operands are assigned. Structural induction on the finite truth tables of $\neg, \land, \lor, \to$ confirms monotonicity (and De Morgan / distributivity identities), and maximality of $\mathbf{F}, \mathbf{T}$ under $\sqsubseteq$ yields (2). $\square$

**Scope note & Bochvar ($B_3$) contrast.** Spec §2.2 also mentions non-monotone meta-predicates (`is_absent`, `is_unknown`, `is_undecided`, `is_unset`) outside pure $K_3$; Theorem 1.1 applies strictly to pure $K_3$ formulas. Under weak Kleene / Bochvar logic ($B_3$), $\mathbf{U}$ is infectious ($\mathbf{F} \land_{B_3} \mathbf{U} = \mathbf{U}$), which would prevent a known false conjunct from suppressing irrelevant downstream questions. [`verify.py`](verify.py) checks all $3^3 = 27$ triples for $K_3$ lattice laws and witnesses $\mathbf{F} \land_{K_3} \mathbf{U} = \mathbf{F} \ne \mathbf{U} = \mathbf{F} \land_{B_3} \mathbf{U}$.

---

## 2. Acyclic Guard Graph, Bounded-Arity GAC Fixed Points, & Completeness Hierarchy

### Proposition 2.1 (Acyclic Guard Stratification)

Construct the directed dependency graph $G_Q = (V, E_Q)$ with an edge $u \to v$ whenever a question binding $v$ has guard $g_q$ referencing $u$. Verifying $G_Q$ via deterministic 3-color DFS (`unvisited`, `visiting`, `done`) rejects both self-loops and multi-variable cycles, guaranteeing a topological order in which every guard depends only on strictly earlier variables and preventing circular guard deadlocks. (Checking the reversed graph `bind_var -> guard_var`, as `interrogate.py` does, detects the exact same cycles.)

### Theorem 2.2 (GAC Fixed-Point Confluence & Soundness)

Let $\mathcal{L} = \prod_{v \in V} 2^{D_{\text{std}}(v)}$ be ordered by componentwise inclusion $\subseteq$. Initialize each domain by partitioning all variable states:

$$D^{(0)}(v) = \begin{cases} \{d\}, & v \text{ assigned } d \in D_{\text{std}}(v) \text{ and } (v, d) \notin R_{\text{retired}}, \\ \emptyset, & v \text{ assigned } d \notin D_{\text{std}}(v) \text{ or } (v, d) \in R_{\text{retired}}, \\ D_{\text{std}}(v) \setminus R_{\text{retired}}(v), & v \text{ unset or } v \in E. \end{cases}$$

For each forbidden-state hard rule $r$ with non-empty scope $S_r$, define the support filter

$$\text{revise}_r(D)(v) = \left\{c \in D(v) : \exists \alpha \in \prod_{u \in S_r \setminus \{v\}} D(u),\ \llbracket r \rrbracket_{K_3}(\alpha \cup \{v \mapsto c\}) \ne \mathbf{T}\right\}.$$

(Rules with empty scope $S_r = \emptyset$ immediately fail iff $\llbracket r \rrbracket_{K_3}(\emptyset) = \mathbf{T}$.) Iterating a fixed rule set $\mathcal{R}$ of active $\text{revise}_r$ filters until no domain shrinks satisfies:

1. **Finite termination:** Each strict shrinking step removes at least one element from $\bigsqcup_v D(v)$, so at most $\sum_{v \in V} |D^{(0)}(v)|$ domain deletions occur before reaching a fixed point.
2. **Confluence:** Every $\text{revise}_r$ is deflationary ($\text{revise}_r(D) \subseteq D$) and $\subseteq$-monotone on the finite lattice $\mathcal{L}$. For any common fixed point $F \subseteq D^{(0)}$ of $\mathcal{R}$, induction over chaotic iteration steps $D^{(t)}$ yields $F \subseteq D^{(0)}$ at $t = 0$ and $F = \text{revise}_r(F) \subseteq \text{revise}_r(D^{(t)}) = D^{(t+1)}$ whenever $F \subseteq D^{(t)}$. Thus $D^* \supseteq F$ for every common fixed point $F \subseteq D^{(0)}$, making $D^*$ the unique greatest common fixed point independent of traversal order. *(Note on bounded-product guards: when a rule activates mid-run only after $\prod_{v \in S_r} |D(v)| \le M_{\max}$, activation is monotone in shrinking domains, so soundness holds unconditionally and every feasible completion survives.)*
3. **Soundness:** Any satisfying global completion $\beta \in \prod_v D^{(0)}(v)$ satisfies $\beta(v) \in D^*(v)$ for all $v$. Hence $D^*(v) = \emptyset$ proves global unsatisfiability (`UNSAT`), and $D^*(v) = \{d^*\}$ proves $\beta(v) = d^*$ in every valid completion (sound singleton deduction). $\square$

### Theorem 2.3 (Uncapped Separation $K_3 \subsetneq \text{GAC} \subsetneq \text{Sat}$ & Bounded-Arity Incomparability)

Uncapped GAC strictly dominates local $K_3$ and is strictly dominated by exact `Sat()`, whereas **local $K_3$ and arity-capped $\text{GAC}_{a \le 4, M \le 256}$ are incomparable**:

- **Witness A (`unknown`-mediated conflict; $K_3 \not\supseteq \text{GAC}$):** Over `externalB2B = true`, `joinType = unknown`, `profileAuth = ad-ds-smb` with forbidden rules `(externalB2B = true ∧ joinType = hybrid-entra-joined)` and `(profileAuth = ad-ds-smb ∧ joinType ≠ hybrid-entra-joined)`, local $K_3$ evaluates both rules to $\mathbf{U}$. Both capped and uncapped GAC eliminate both values of `joinType` (`hybrid-entra-joined` by rule 1, `entra-joined` by rule 2), yielding $D^*(\text{joinType}) = \emptyset$ (`UNSAT`).
- **Witness B (Odd cycle $C_3$; $\text{GAC} \subsetneq \text{Sat}$):** Three binary variables $x_1, x_2, x_3 \in \{0, 1\}$ with forbidden equality rules $x_1 = x_2$, $x_2 = x_3$, and $x_3 = x_1$. Every value of every variable has a valid partner in each binary rule, so even uncapped GAC leaves $D^* = D^{(0)}$ untouched (`0` deletions). Exhaustive `Sat()` checks all $2^3 = 8$ assignments and proves `UNSAT` ($0/8$ satisfying).
- **Witness C (Arity cap; $\text{GAC}_{a \le 4} \not\supseteq K_3$):** On singleton domains $D^{(0)}(v_i) = \{1\}$ for $i = 0, \dots, 4$ with the arity-5 forbidden rule $\bigwedge_{i=0}^4 (v_i = 1)$, local $K_3$ evaluates the rule to $\mathbf{T}$ (conflict detected) and both uncapped GAC and `Sat()` reject it—yet `max_arity = 4` GAC skips the rule and reports feasible.

Together, Witnesses A and C prove $K_3 \parallel \text{GAC}_{a \le 4, M \le 256}$ (incomparable unless capped GAC still checks singleton/empty-scope rules directly), while Witnesses A, B, and C establish $K_3 \subsetneq \text{GAC} \subsetneq \text{Sat}$ for uncapped GAC.

**Separated complexity bounds.** Across $k$ cohorts, interactive probes are bounded by $O(k \cdot |Q|)$ per monotonic questioning pass between repair retractions. Each bounded-arity GAC pass evaluates at most $|R_{\text{hard}}| \cdot a_{\max} \cdot M_{\max}$ tuple checks (polynomial in $|R_{\text{hard}}|$ and $|V|$ for fixed $a_{\max} = 4, M_{\max} = 256$). Exact `Sat()` decides an **NP-complete** feasibility problem (exponential in $|V|$ worst-case), bounded operationally by deterministic `node_budget` returning tri-state `UNKNOWN` $\to$ `incomplete`; `QuickXPlain` and `FastDiag` are worst-case exponential in consistency checks.

---

## 3. Conflict Explanation (`QuickXPlain`), Priority Diagnosis (`FastDiag`), & Repairs

Let $B_{\text{bg}}$ be consistent ($\text{Sat}(B_{\text{bg}}) = \text{SAT}$) and let $C_{\text{user}} = [c_1, \dots, c_m]$ be an ordered list of $m = |C_{\text{user}}|$ user assertions with $C_{\text{prior}}$ placed strictly before $C_{\text{confirmed}}$ (least-preferred first).

- A subset $U \subseteq C_{\text{user}}$ is a **Minimal Unsatisfiable Subset (MUS)** if $\neg \text{Sat}(B_{\text{bg}} \cup U)$ and $\text{Sat}(B_{\text{bg}} \cup (U \setminus \{c\}))$ for all $c \in U$.
- A subset $\Delta \subseteq C_{\text{user}}$ is a **Minimal Correction Subset (MCS)** (diagnosis) if $\text{Sat}(B_{\text{bg}} \cup (C_{\text{user}} \setminus \Delta))$ and $\neg \text{Sat}(B_{\text{bg}} \cup (C_{\text{user}} \setminus \Delta'))$ for every proper subset $\Delta' \subsetneq \Delta$.

### Theorem 3.1 (Soundness, Priority Preservation, & Reiter Hitting-Set Duality)

1. **`QuickXPlain` (Junker, 2004):** When $\text{Sat}(B_{\text{bg}}) = \text{SAT}$ and $\neg \text{Sat}(B_{\text{bg}} \cup C_{\text{user}})$, recursive divide-and-conquer splitting returns an exact MUS $U \subseteq C_{\text{user}}$ of size $k = |U| \ge 1$. On entry to recursive call `qx(B, C, bg_changed)`, an entry guard immediately returns `[]` if `bg_changed` and $\neg \text{Sat}(B_{\text{bg}} \cup B)$; strictly on the splitting path, $B_{\text{bg}} \cup B$ is consistent and $B_{\text{bg}} \cup B \cup C$ is inconsistent. Total oracle checks (including initial $B_{\text{bg}}$-only and $B_{\text{bg}} \cup C_{\text{user}}$ checks) are bounded by $2k \lceil \log_2(m/k) \rceil + 2k + 2$.
2. **`FastDiag` (Felfernig et al., 2012):** Ordered with $C_{\text{prior}}$ as the prefix and $C_{\text{confirmed}}$ as the suffix (rejecting inconsistent $B_{\text{bg}}$ even when $C_{\text{user}} = \emptyset$), `FastDiag` returns the anti-lexicographically preferred MCS $\Delta$. Whenever $\text{Sat}(B_{\text{bg}} \cup C_{\text{confirmed}}) = \text{SAT}$, the returned diagnosis satisfies $\Delta \subseteq C_{\text{prior}}$—confirmed stakeholder commitments are never relaxed if retiring defeasible priors suffices.
3. **Reiter Hitting-Set Duality:** Every MCS $\Delta$ hits every MUS $U$ ($\Delta \cap U \ne \emptyset$), because omitting all elements of $\Delta$ yields a consistent subset, which cannot contain any inconsistent subset $U$.

### Proposition 3.2 (Retraction vs. Concrete Replacement & No-`unknown`-Coercion)

Retracting an MCS $\Delta$ restores feasibility only by leaving variables unset. Concrete replacement searches strictly inside $D_{\text{std}}(v) \setminus (\{v_{\text{bad}}\} \cup R_{\text{retired}}(v))$, guaranteeing zero coercion to `unknown` or `undecided`.

**Non-jointness of single-variable proposals.** Consider $x, y \in \{0, 1, 2\}$ with allowed pairs strictly $\{(1, 2), (2, 1)\}$ (the other $7$ pairs forbidden), user input $[(x, 0), (y, 0)]$, and MCS $\Delta = \{(x, 0), (y, 0)\}$. After removing $\Delta$:

- Single-variable testing returns $x \in \{1, 2\}$ (since $(1, 2)$ and $(2, 1)$ witness feasibility) and $y \in \{1, 2\}$.
- Yet simultaneous independent picks $(x, y) = (1, 1)$ and $(2, 2)$ are **both `UNSAT`**.

Thus independent per-variable repair proposals (as currently implemented in `interrogate.py`) are sound *one variable at a time*, not jointly sound when $|\Delta| \ge 2$. Spec §3.3 addresses small conflicts by jointly filtering tuples up to Cartesian product cap `256` (which in [`verify.py`](verify.py) admits strictly $\{(1, 2), (2, 1)\}$). When $\prod_{v \in \Delta} |D_{\text{cand}}(v)| > 256$, prefix filtering cannot restore joint soundness—full joint soundness requires failing closed to `incomplete`.

---

## 4. Bounded Termination & Explicit Lexicographic Measure

### Theorem 4.1 (Finite Termination Under Budgets)

For finite $V$, finite standard domains $D_{\text{std}}(v)$ with total pairs $S = \sum_{v \in V} |D_{\text{std}}(v)|$, finite question set $Q$, finite break-predicate set $B$, finite user count $|U| \ge 1$, and positive budgets $(\text{maxLeafCohorts}, \text{maxRepairIterations}, \text{node\_budget})$, consider the well-founded lexicographic tuple

$$\mu = \bigl(\text{maxLeafCohorts} - \#\text{leaves},\ \text{globalRepairBudget} - \#\text{repairIters},\ \min(|V|, |Q|) - \#\text{probesInLeaf}\bigr) \in \mathbb{N}^3$$

where each transition strictly decreases the leftmost coordinate it modifies without increasing any earlier coordinate:

1. **Cohort splitting ($\sigma$):** Splitting a cohort of size $u \ge 2$ into non-empty subsets $a, b \ge 1$ ($a + b = u$) strictly increases $\#\text{leaves}$ by $1$ (decreasing coordinate 1). Without reusing break predicates, branch depth is bounded by $\min(|B|, |U| - 1)$, and total leaf cohorts are bounded by $L = \min(|U|, 2^{|B|}, \text{maxLeafCohorts})$.
2. **Conflict repair loop:** Every non-final repair iteration retires at least one previously unretired `(var, val)` pair into $R_{\text{retired}} \subseteq \bigsqcup_{v} (\{v\} \times D_{\text{std}}(v))$ and increments $\#\text{repairIters}$ (decreasing coordinate 2). Globally, total iterations are bounded by $\min(S + 1,\ \text{globalRepairBudget})$ (or $\min(S + 1,\ L \cdot \text{maxRepairIterations})$ when capped per leaf).
3. **Questioning within a leaf:** Under a one-use-per-question rule where each probe resolves at least one unanswered variable, probes in one monotonic pass between retractions are bounded by $\min(|V|, |Q|)$ (decreasing coordinate 3; total probes across repair passes are bounded by $\min(|V|, |Q|) \cdot (1 + \#\text{repairIters})$).
4. **Per-call finiteness:** Every `Sat()` call terminates internally within `node_budget` explored nodes, returning `UNKNOWN` ($\to$ `incomplete`) rather than diverging.

Hence every interrogation run exits finitely in `aligned`, `aligned-with-blockers`, `blocked` (unsatisfiable without repair), or `incomplete`. $\square$

---

## 5. Persona Bifurcation ($\sigma$), Joint Coupling, & Fixed-Floor Cost Subadditivity

### Theorem 5.1 (Local-to-Global Insufficiency)

A persona split $\sigma(s, U_{\text{sub}}) \to (s_{\text{base}} \text{ on } U \setminus U_{\text{sub}},\, s_{\text{exc}} \text{ on } U_{\text{sub}})$ cannot guarantee estate-wide feasibility from per-cohort checks alone when cohorts share additive resource caps $L$ (such as `hostsPerStamp <= 400` or storage-account throughput/capacity ceilings). Specifically, $k$ cohorts each using $h_i \le L$ satisfy every local check while violating the joint constraint whenever $\sum_{i=1}^k h_i > L$ (up to $k$-fold overshoot). In the `T6` witness, two `250`-host cohorts satisfy `<= 400` individually yet fail jointly at $250 + 250 = 500 > 400$.

### Theorem 5.2 (Exact Fixed-Floor Subadditivity — Single-Dimension Provisioned v1 Scope)

For a pooled cohort of $u \ge 1$ users with headroom $h \ge 0$, user density $\rho > 0$, **integer** minimum host floor $H_{\min} \ge 1$, raw profile size $p_{\text{raw}} > 0$, packing ceiling $1 - \gamma \in (0, 1]$ (giving effective footprint $p_{\text{eff}} = p_{\text{raw}} / (1 - \gamma)$), and **single-dimension continuous-GiB** Provisioned v1 storage floor $S_{\min} \ge 0$, define

$$H(u) = \max\!\left(H_{\min},\ \left\lceil \frac{u(1+h)}{\rho} \right\rceil\right), \qquad S(u) = \max\!\left(S_{\min},\ u \cdot p_{\text{eff}}\right).$$

For every non-trivial split $a + b = u$ with $a, b \ge 1$, let $\Delta H = H(a) + H(b) - H(a+b)$ and $\Delta S = S(a) + S(b) - S(a+b)$. Then:

1. **Compute floor bounds:** $0 \le \Delta H \le H_{\min}$, so $\Delta C_{\text{compute}} = c_H \cdot \Delta H \in \{0, c_H, \dots, H_{\min} c_H\} \ge 0$. Moreover, if both cohorts satisfy $\min(a, b)(1+h)/\rho > H_{\min} - 1$ (since $H_{\min}$ is an integer, each ceiling is $\ge H_{\min}$ and their sum is $\ge 2H_{\min} - 1$), then $\Delta H \in \{0, 1\}$ (pure ceiling rounding). *(For $H_{\min} = 0$ scale-to-zero, the ceiling gap can still reach $1$, so the cap becomes $\max(H_{\min}, 1)$.)*
2. **Storage floor bounds (1D continuous-GiB v1):** $0 \le \Delta S \le S_{\min}$, so $\Delta C_{\text{storage}} = c_S \cdot \Delta S \ge 0$.
3. **Zero-Storage-Penalty Threshold (1D continuous-GiB v1):** Whenever $\min(a, b) \ge u_S^* = \left\lceil S_{\min} / p_{\text{eff}} \right\rceil$, both cohorts clear the storage floor and $\Delta S = 0$ identically ($\Delta C_{\text{storage}} = 0$).

*Proof.* For $\Delta H$: let $f(u) = \lceil u(1+h)/\rho \rceil$. Since $f$ is subadditive ($f(a+b) \le f(a) + f(b)$) and $H(a), H(b) \ge H_{\min} \ge 1$, we have $H(a+b) = \max(H_{\min}, f(a+b)) \le \max(H_{\min}, f(a) + f(b)) \le H(a) + H(b)$, giving $\Delta H \ge 0$. For the upper bound, check the three cases: if both $a, b$ hit the floor, $\Delta H = 2 H_{\min} - H(a+b) \le H_{\min}$; if exactly one hits the floor (say $H(a) = H_{\min}, H(b) = f(b)$), monotonicity $H(a+b) \ge f(b)$ gives $\Delta H \le H_{\min}$; if neither hits the floor, $\Delta H = f(a) + f(b) - f(a+b) \in \{0, 1\} \le H_{\min}$. For $\Delta S$, replace $f$ with the linear function $g(u) = u \cdot p_{\text{eff}}$, which satisfies $g(a) + g(b) - g(a+b) = 0$ identically, yielding both $0 \le \Delta S \le S_{\min}$ and exact equality $\Delta S = 0$ whenever $\min(a, b) \cdot p_{\text{eff}} \ge S_{\min}$. $\square$

**Application to `T6` `H6.4` (`centralus-2026-12-22`, `ahbHourly` basis).** With `Standard_D8ads_v5` at **`ahbHourly` `$0.466/hr`** $\times 220$ active hr/mo $= \$102.52$/host-mo (eligible Windows client license assumed; **not** the runtime default `windowsPaygHourly` `$0.834/hr` = `$183.48`/host-mo, which is $1.79\times$ higher), $h = 0.10$, $\rho = 32$, $H_{\min} = 2$, $p_{\text{raw}} = 30$ GiB, packing ceiling $0.80$ ($p_{\text{eff}} = 37.5$ GiB = $75/2$ GiB), $S_{\min} = 100$ GiB (`Premium Files v1`), and $c_S = \$0.181$/GiB-mo:

$$u_S^* = \left\lceil \frac{100}{37.5} \right\rceil = \left\lceil \frac{8}{3} \right\rceil = 3 \text{ users}.$$

Hence at $N = 200$ (single pool: $7$ hosts, $7500$ GiB, `$2,075.14`/mo AHUB; `$2,641.86`/mo PAYG), every 1D continuous-GiB v1 split with $\min(u_{\text{sub}}, 200 - u_{\text{sub}}) \ge 3$ has `Storage Δ = $0.00` identically:

| $u_{\text{sub}}$ | Split hosts | $\Delta H$ | $\Delta C_{\text{compute}}$ (`ahbHourly`) | $\Delta C_{\text{storage}}$ (exact rational) | $\Delta C_{\text{storage}}$ (bin64 rounded) |
|---:|---:|---:|---:|---:|---:|
| `2` | `9` (`7 + 2`) | `+2` | `+$205.04` (`+$366.96` PAYG) | `+$4.525` ($181/40$) | `+$4.52` |
| `5, 10, 15, 25` | `9` (`7 + 2`) | `+2` | `+$205.04` (`+$366.96` PAYG) | `$0.00` | `$0.00` |
| `40` | `8` (`6 + 2`) | `+1` | `+$102.52` (`+$183.48` PAYG) | `$0.00` | `$0.00` |
| `64` | `8` (`5 + 3`) | `+1` | `+$102.52` (`+$183.48` PAYG) | `$0.00` | `$0.00` |

Note the subtle IEEE-754 artifact at $u_{\text{sub}} = 2$: the exact rational storage penalty is $25 \times \frac{181}{1000} = \frac{181}{40} = \$4.525$/mo (total penalty `$209.565`/mo AHUB; `$371.485`/mo PAYG), while binary64 evaluates `25 * 0.181 = 4.5249999999999995`, rounding down to `$4.52` (`$209.56` AHUB / `$371.48` PAYG, `+14.1%` over `$2,641.86`).

**Scope, excluded meters, Provisioned v2, & teardown friction.** Per `T6-calibration-sweep.md` and Spec §3.5, the table above prices steady-state compute (`220` active hr/mo autoscale, `MinActive=0%`, `$0/mo` Ephemeral OS disk) and continuous-GiB `Premium Files v1` capacity only, for **`commercial:centralus`** (`Standard_D8ads_v5` is `unavailable` in 5/6 non-Global catalog regions, which fail closed to `status="unknown"`; `Standard_D4ads_v5` acts as a `0.5x` proxy, and caps do not query live `standardDADSv5Family` vCPU quota). It excludes standing/isolation meters (Private Endpoint `$7.30/mo`, Private DNS Zone `$0.50/mo`, NAT Gateway `$32.85/mo`, Azure Firewall `$288.35–$1,277.50/mo`, Log Analytics `$2.76/GB` above `5 GB/mo`, Sentinel `$5.22/GB`, egress, Cloud Cache `2x` storage + local disk), 24/7 or ODCR compute (`730` hr/mo: `$340.18/mo` AHUB / `$608.82/mo` PAYG per host, `3.32x` higher), and `P10_LRS` managed OS disks (`$19.71/mo` per host, `+$39.42/mo` per 2-host floor). Under **Provisioned v2** 3-dimension billing (SSD `minGiB=32` / `freeIopsBase=3000` / `freeThroughputBaseMibps=100`; HDD `freeIopsBase=0`, `freeThroughputBaseMibps=0` with Spec §3.5 floors `500` IOPS `$24.82/mo` + `60` MiB/s `$4.42/mo` = `$29.24/mo` per share before GiB) or discrete quota rounding increments, universal $\Delta C_{\text{storage}} = \$0.00$ does **not** hold. Operational wave transitions also incur residual friction outside steady-state math (Spec §4.2: 24-hour Provisioned scale-down lock-in, snapshot overflow, dual-running overlap, and orphaned `P10_LRS` disks on incomplete teardown).

---

## 6. Fail-Closed Governance Contracts

### Proposition 6.1 (Exact `wave-00` Pilot Sizing Breakpoints)

The pilot sizing formula $\text{wave00Size}(N) = \min\!\left(N, \min\!\left(250, \max\!\left(5, \lceil 3N/100 \rceil\right)\right)\right)$ for integer $N \ge 1$ is non-decreasing, satisfies $1 \le \text{wave00Size}(N) \le \min(N, 250)$, and equals the exact integer piecewise function:

$$\text{wave00Size}(N) = \begin{cases} N, & 1 \le N \le 5, \\ 5, & 6 \le N \le 166, \\ \lfloor (3N + 99) / 100 \rfloor, & 167 \le N \le 8300, \\ 250, & N \ge 8301. \end{cases}$$

The interior breakpoints follow from $3 \cdot 166 = 498 \le 500 < 501 = 3 \cdot 167$ and $3 \cdot 8300 = 24900 \implies \lceil 249.00 \rceil = 249$, whereas $3 \cdot 8301 = 24903 \implies \lceil 249.03 \rceil = 250$ (hitting `250` at $N = 8301$, even though the unceiled ratio $3N/100$ crosses `250` at $N = 8334$). [`verify.py`](verify.py) confirms agreement with `math.ceil(0.03 * N)` across all $1 \le N \le 10000$, though integer arithmetic eliminates IEEE-754 dependence across runtimes.

### Proposition 6.2 (Fail-Closed Waiver Intervals & Complementary `<10` Suppression)

- **Waivers (`ADR 0065`):** Replacing unsigned `expired: bool` with deterministic `evaluationDate = intake.answeredOn`, a `C19` waiver is active iff both dates match strict `^[0-9]{4}-[0-9]{2}-[0-9]{2}\Z`, `approverRole` is in the 4-role enum, `expiryDays` $\in \{30, 90, 180, 365\}$, `evidenceHash` matches `^sha256:[0-9a-f]{64}$`, date addition does not overflow, and `approvedOn <= evaluationDate <= approvedOn + expiryDays`. *Trust-boundary limit:* these checks guard against schema omissions and clock drift, not maliciously backdated `answeredOn`, unauthenticated `approverRole`, or revocation—and redacted exports strip `approverRole`/`approvedOn`, rendering redacted waivers informational/inactive.
- **Complementary `<10` suppression:** Publishing `hasSuppressedSmallCohorts: true` alongside a partition where only one cohort is suppressed reveals the hidden cell by subtraction whenever exact total $N$ is known (even with `2+` visible cohorts). Suppressing **at least two** cohorts whenever any cell is `< 10` (dropping the smallest visible cohort if only one cell was `< 10`, or blanking all if $\le 1$ remains visible) closes exact-`N` single-cell differencing. This is **disclosure-risk reduction**, not formal differential privacy or $k$-anonymity (see planned `M04`).

### Proposition 6.3 (RFC 8785 JCS UTF-8 Canonicalization Order)

RFC 8785 (JSON Canonicalization Scheme) emits **UTF-8** bytes and sorts object keys by **UTF-16BE code units** (not Unicode code points) with no Unicode pre-normalization; `avd-ops` (`ADR 0065`, Spec §6) additionally layers a strict safe-integer guard $|n| \le 2^{53} - 1$ (`-0.0` $\mapsto$ `0`, rejecting non-finite floats and lone UTF-16 surrogates). The minimal witness pair $k_1 = \text{U+E000}$ (BMP private use, `57344`) and $k_2 = \text{U+10000}$ (supplementary plane, `65536`, UTF-16BE `D8 00 DC 00`) flips order between code points ($k_1 < k_2$) and RFC 8785 key order (`D8 00 DC 00` $<$ `E0 00`, so $k_2 < k_1$).

---

## 7. Calibration Reconciliation & Epistemic Limits

### Frozen `T6` Simulator vs. Live `scripts/interrogation/interrogate.py`

The locked pre-registration sweep (`docs/thesis/T6-calibration-sweep.md`, `calibrate_interrogation.py`) ran over `21` hard rules, whereas live `scripts/interrogation/constraints.yaml` carries `32` domains (`est: 8`, `sub: 8`, `hp: 16`), `25` rules (`23` hard, `2` soft; arities `{1: 1, 2: 21, 3: 2, 4: 1}` with arity-4 rule `scp-mobile-byod-mam`), `32` questions (`25` `loadBearing`), and `8` `aggregateRules` (`4` `infeasible`, `4` `tension`).

| Unknown rate | Metric | Frozen `T6` (`21` hard rules) | Live `interrogate.py` (`23` hard rules) |
|---|---|---:|---:|
| `0%` | `flat` / `static` / `active-info-gain` / `active-mrv` | `32.0` / `28.0` / `21.0` / `21.5` | `32.0` / `22.0` / `18.0` / `19.0` |
| `0%` | `active-info-gain` reduction vs. `flat` / `static` | `34.4%` / `25.0%` | `43.8%` / `18.2%` |
| `20%` | `flat` / `static` / `active-info-gain` / `active-mrv` | `32.0` / `30.0` / `23.5` / `24.0` | `32.0` / `24.0` / `20.0` / `21.0` |
| `40%` | `flat` / `static` / `active-info-gain` / `active-mrv` | `32.0` / `30.0` / `26.0` / `26.0` | `32.0` / `25.5` / `23.5` / `24.0` |
| All | GAC singleton deductions oracle-verified | `788 / 788` | `457 / 457` |

Live `run_h64_sweep` (`ahbHourly`) matches `T6-calibration-sweep.md` Sweep 4B (`7` cells) identically and Sweep 4A (`42` cells, `30.8%–42.6%` savings at $f = 0.50$ and `66.9%–83.7%` savings at $f \le 0.10$ strictly against the all-personal fallback) on user splits, all-personal totals, and savings percentages—with three exact `.xx5` cells differing by `$0.01/mo` in `splitMo` due to IEEE-754 binary64 rounding: `(100, 0.02)` (`1,217.20` vs `1,217.19`), `(500, 0.02)` (`5,778.42` vs `5,778.41`), and `(1000, 0.15)` (`19,490.48` vs `19,490.47`). Note that `T6` `H6.4` also requires evaluating feasible no-split alternatives (e.g., all-pooled with remediation/RemoteApp), not only the all-personal fallback.

### Documented Implementation-vs-Spec Deltas (Follow-Up Hardening Deferred)

- **Rule arity & `aggregateRules` ceilings:** `ADR 0061`/`0062` and Spec §2.1 cite `arity <= 3`, whereas `constraints.yaml` includes arity-4 rule `scp-mobile-byod-mam` (`max_arity = 4` in `prune_domains_gac`). `constraints.yaml` `aggregateRules` also differ from `retail-catalog.snapshot.json`/Spec §2.1: HDD caps `20000` IOPS / `300` MiB/s (vs. Provisioned v2 `50000` / `5120`), SSD `100000` (v1 vs. `102400` v2), and SSD metadata IOPS `35000` (cached only; omits uncached `12000` ceiling).
- **Single-variable vs. joint repair & `UNKNOWN` handling:** `propose_replacement_repairs` tests variables in `mcs` individually rather than jointly filtering tuples up to `256` (Spec §3.3), and silently drops candidates on `status == "UNKNOWN"` instead of propagating `incomplete`.
- **Non-interactive loop, `UNKNOWN`, & `joint_check` status:** `run_interrogation` breaks after one diagnosis pass when answers are static, `_is_consistent_subset` raises `RuntimeError` on `UNKNOWN` instead of mapping directly to `incomplete`, `run_interrogation` does not update `status` on `joint_check` failure, and duplicate `predicateId` splits are not rejected.
- **Pricing defaults, staleness, & conditional tension:** `run_interrogation` defaults `_load_default_rate_snapshot()` to `ahub_eligible_attested=False` (`windowsPaygHourly`), while `run_h64_sweep` defaults to `True` (`ahbHourly`); CLI `--now` and `run_h64_sweep` pass `now_date=None`, bypassing `freshnessDays=30` staleness checks; and `activeTensions[]` does not yet emit conditional tensions when `costGuards[]` returns `status="unknown"` or `fixedFloorPenaltyDisclosed=true`.
- **Fingerprint, waivers, & `<10` suppression paths:** `run_interrogation` retains `<10` cohort stubs inside exported `cohorts[]` and `designFingerprint` (whereas `ADR 0065` scopes `designFingerprint` to `{"activeWaivers", "resolvedScopeVectors"}`), passes `waivers` through without expiry validation, and `build_intake_from_bundle` checks `len(cohorts_list) <= 1` rather than counting visible `>= 10` cohorts / ensuring `>= 2` withheld cells.
- **Storage tier billing:** `evaluate_cost_guard` implements Provisioned v1 (`100 GiB` floor, `1.25x` packing) only, not Provisioned v2 3-dimension SSD/HDD billing.

### Epistemic Limits

- **`aligned` is relative to encoded rules:** A solver run proves consistency with `constraints.yaml` and `aggregateRules`, not completeness against unmodeled legacy application quirks or future Azure platform changes.
- **Parked human studies:** Empirical hypotheses `H6.2` (external ground-truth accuracy), `H6.3` (behavioral probes vs. jargon), and `H6.5` (redacted LLM pre-filler) remain parked per the `2026-12-24` `T6` amendment.
- **Worst-case complexity:** `Sat()` decides an NP-complete feasibility problem and `QuickXPlain`/`FastDiag` are worst-case exponential in consistency checks; bounded budgets trade completeness for guaranteed deterministic exit.

---

## Reproducing checks offline

Run the standalone pure-stdlib verifier in isolated mode (`-I`) and check catalog integrity:

```powershell
py -3 -I math/002-deterministic-design-interrogation-csp/verify.py
py -3 scripts/math/build_math.py --check
```
