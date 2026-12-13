# VYBRIX Ramanujan Periodicity Transform (RPT) Engine

This document describes the standalone mathematical engine implemented in `backend/app/ramanujan/` based on P. P. Vaidyanathan and S. Tenneti (*"Ramanujan Sums in the Context of Signal Processing—Part I: Fundamentals"* and *"Part II: FIR Representations and Applications"*, *IEEE Transactions on Signal Processing*, 2014, DOI `10.1109/TSP.2014.2331624`).

---

## 1. Module Architecture (`backend/app/ramanujan/`)

- `mobius.py` — Strict integer validation, prime factorization (`prime_factors`), Möbius function `mobius(n)`, and positive divisor enumeration `divisors(n)`.
- `sums.py` — Euler's totient `euler_totient(n)`, direct complex-exponential definition `ramanujan_sum_direct(q, n)`, exact integer Hölder evaluation `ramanujan_sum(q, n)`, and vectorized periodic generator `ramanujan_sum_sequence(q, length)`.
- `subspaces.py` — Integer Ramanujan basis matrix $T_q^{(N)} \in \mathbb{Z}^{N \times \varphi(q)}$, circulant periodic matrix $B_q^{(N)} \in \mathbb{Z}^{N \times N}$, Gram matrix $G_q^{(N)} = (T_q^{(N)})^T T_q^{(N)}$, explicit orthogonal projector $P_q^{(N)} = T_q^{(N)} (G_q^{(N)})^{-1} (T_q^{(N)})^T$, and scalable subspace projection `project_onto_subspace(signal, q)`.
- `transform.py` — Strict 1D real finite signal validation (`validate_signal`), finite-duration decomposition `finite_rpt`, signal reconstruction `reconstruct_signal`, pointwise residual `reconstruction_residual`, and divisor-coverage diagnostics `assess_divisor_coverage`.
- `features.py` — Statistical evidence testing (`periodicity_status`), repeating vs. full-length subspace separation, three comparative entropy measures (`dimension_normalized_entropy`, `raw_energy_entropy`, `reference_normalized_entropy`), isotropic-floor-normalized `peak_to_mean_strength`, and `top_periodicities`.
- `composite.py` — Composite-window RPT (`generate_smooth_composite_lengths`, `select_composite_windows`, `composite_window_rpt`, `multi_window_composite_rpt`) supporting `blind_discovery` (greedy set cover) and `candidate_guided` modes with full sample accounting.

See [RAMANUJAN_FEATURE_REFINEMENT.md](RAMANUJAN_FEATURE_REFINEMENT.md) for Phase 3 feature refinement tables, entropy comparisons, and synthetic SNR results.

---

## 2. Mathematical Formulation

### A. Ramanujan Sums, Möbius Function, and Totient
For period $q \ge 1$ and sample index $n \in \mathbb{Z}$, the Ramanujan sum is defined as:

$$c_q(n) = \sum_{\substack{1 \le k \le q \\ \gcd(k, q) = 1}} e^{j 2\pi k n / q}.$$

Although written with complex roots of unity, $c_q(n)$ is always real, integer-valued, $q$-periodic, and even ($c_q(-n) = c_q(n)$). Using Hölder's identity with $g = \gcd(q, |n|)$:

$$c_q(n) = \mu\!\left(\frac{q}{g}\right) \frac{\varphi(q)}{\varphi(q / g)},$$

computed in exact integer arithmetic in `ramanujan_sum` and cross-validated against `ramanujan_sum_direct`.

### B. Ramanujan Subspaces, Basis Matrix, and Gram Projection
For any divisor $q \mid N$:

1. **Basis Matrix $T_q^{(N)} \in \mathbb{Z}^{N \times \varphi(q)}$:**
   For $q \ge 3$, the $q$ circular shifts of $c_q$ span a $\varphi(q)$-dimensional subspace $S_q \subset \mathbb{R}^N$ ($\varphi(q) < q$), so all $q$ shifts are linearly dependent. Selecting the first $\varphi(q)$ shifts gives a full-column-rank basis:
   $$(T_q^{(N)})_{n, l} = c_q\big((n - l) \bmod q\big), \qquad 0 \le n < N,\; 0 \le l < \varphi(q).$$
2. **Gram Matrix $G_q^{(N)} \in \mathbb{Z}^{\varphi(q) \times \varphi(q)}$:**
   $$G_q^{(N)} = (T_q^{(N)})^T T_q^{(N)}.$$
3. **Orthogonal Projection Matrix $P_q^{(N)} \in \mathbb{R}^{N \times N}$:**
   $$P_q^{(N)} = T_q^{(N)} \big(G_q^{(N)}\big)^{-1} (T_q^{(N)})^T.$$
   When $q \mid N$, this equals $\frac{1}{N} B_q^{(N)}$ where $(B_q^{(N)})_{m,n} = c_q((m-n) \bmod q)$.

**Why $B_q / q$ cannot be applied arbitrarily:** On a single period ($N = q$), $P_q^{(q)} = B_q^{(q)} / q$. On a longer signal ($N > q$ with $q \mid N$), $(B_q^{(N)})^2 = N B_q^{(N)}$, so dividing by $q$ instead of $N$ rescales projections by $N / q$ and breaks idempotence ($P^2 \neq P$). When $q \nmid N$, $B_q^{(N)} / N$ is neither symmetric-orthogonal across subspaces nor complete.

### C. Finite-Duration RPT & Scalable Equivalence
For any finite signal $x \in \mathbb{R}^N$:

$$x = \sum_{q \mid N} x_q, \qquad x_q = P_q^{(N)} x, \qquad \|x\|_2^2 = \sum_{q \mid N} \|x_q\|_2^2.$$

For small signals ($N \le 256$), `finite_rpt(..., method="auto")` evaluates $T_q^{(N)} (G_q^{(N)})^{-1} (T_q^{(N)})^T x$ directly. For larger signals ($N > 256$), it uses the exact DFT divisor-partition equivalence (`method="fft"`): every DFT bin $k \in \{0, \dots, N-1\}$ belongs to the unique Ramanujan subspace $S_q^{(N)}$ with $q = N / \gcd(k, N)$. This avoids allocating $O(N^2)$ dense projection matrices (for example, $4096 \times 4096$ in float64 would consume ~128 MB per divisor) while agreeing with the basis-Gram reference to machine precision ($\approx 10^{-11}$–$10^{-15}$).

### D. Per-Degree-of-Freedom Subspace Power ($E_q / \varphi(q)$)
Because subspace $S_q$ has dimension $\varphi(q)$ and $\sum_{q \mid N} \varphi(q) = N$, additive broadband noise distributes expected energy proportionally to $\varphi(q)$ (e.g., $q = N$ absorbs half of white-noise variance when $N$ is even). Dividing subspace energy by $\varphi(q)$ normalizes out dimension bias so true periodicities stand out clearly under noise.

---

## 3. Known Mathematical Limitations (Divisor-of-$N$ Constraint)

1. **Only integer divisors $q \mid N$ are orthogonal basis periods:** Classic finite-duration RPT over length $N$ resolves only periods dividing $N$.
2. **Prime lengths ($N$ prime):** Only $q = 1$ (DC) and $q = N$ divide $N$; no repeating sub-periods ($2 \le q \le N/2$) exist.
3. **Prime-power lengths (e.g., $N = 4096 = 2^{12}$):** Although VYBRIX synthetic CSV files contain 4096 samples, $4096 = 2^{12}$ only admits power-of-2 divisors (`1, 2, 4, ..., 4096`). A $120\text{ Hz}$ tone sampled at $12000\text{ Hz}$ has integer period $q = 100$ samples, which **does not divide 4096**, so classic full-length finite-duration RPT on $N=4096$ cannot isolate $q = 100$ into a single orthogonal subspace; its energy spreads across available divisors (principally $q = 4096$ and $q = 2048$).
4. **Non-integer sample periods ($f_s / f \notin \mathbb{Z}$):** Fractional-sample periods cannot lie inside any single $S_q$ and leak across divisor subspaces.
5. **Handling in future integration:** Either assess `assess_divisor_coverage` transparently, evaluate divisor-agnostic summary features, or frame signals to a highly composite window length (e.g., multiples of `360` or `2520`) / Farey dictionary if non-divisor period estimation is required.

---

## 4. Reproducing Tests & Benchmarks

From `backend/`:

```powershell
# Run full backend validation suite (existing 22 tests + 28 Ramanujan tests)
.\.venv\Scripts\python.exe -m pytest -v

# Run standalone demonstration and benchmark
.\.venv\Scripts\python.exe examples\ramanujan_demo.py
```
