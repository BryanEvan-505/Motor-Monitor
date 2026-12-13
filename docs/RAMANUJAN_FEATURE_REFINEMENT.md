# VYBRIX — Phase 3: Ramanujan Feature Refinement & Composite-Window RPT

## 1. Motivation & Audit Issues Addressed

Following the independent DSP audit of the standalone VYBRIX Ramanujan engine (`backend/app/ramanujan/`), three practical vibration-monitoring issues were identified in `features.py` alongside the prime-power length limitation on `N = 4096 = 2^12`:

1. **Spurious `dominant_period` on unsupported periods:** When an unsupported period (such as `120 Hz` / `q = 100` at `12000 Hz`) leaked `> 95%` of oscillatory energy into the full-length residual subspace $S_N$ (`q = 4096`), `features.py` still reported a minor repeating divisor (`q = 512`) holding `< 1%` of AC energy.
2. **Biased Shannon entropy (`raw_energy_entropy`):** Because subspace $S_q$ has dimension $\varphi(q)$ and broadband Gaussian white noise distributes expected energy proportionally to $\varphi(q)$, Shannon entropy over raw normalized subspace energies $p_q = E_q / E_{\text{AC}}$ scored `0.551` (`N = 4096`) and `0.719` (`N = 3600`) on white noise—nearly indistinguishable from `0 dB` noisy periodic signals (`0.556`)—while falling to `0.018` when unsupported leakage concentrated into $S_N$.
3. **Inflated `peak_to_mean_strength` under $S_N$ leakage:** Including $q = N$ inside the strength ratio made unsupported `120 Hz` at `N = 4096` (`raw_peak_to_mean_strength = 11.62`) look almost as strongly periodic as a true `q = 64` sine (`12.00`).

---

## 2. Feature Extraction Refinements (`features.py`)

### A. Partitioning Repeating Subspaces vs. Full-Length Residual
AC subspaces ($q \ge 2$) are explicitly separated into:
- **Repeating integer-period subspaces:** $D_{\text{rep}}(N) = \{q \mid N : 2 \le q \le \lfloor N / 2 \rfloor\}$ (at least 2 full cycles in $N$).
- **Full-length residual subspace:** $S_N$ (`full_length_residual_energy`, `full_length_residual_ratio`), excluded from `top_periodicities` and repeating rankings.

### B. Minimum Evidence Threshold (`periodicity_status`)
Under Gaussian white noise $x \sim \mathcal{N}(0, \sigma^2 I_N)$, AC energy spans $N - 1$ degrees of freedom and $E_q / \sigma^2 \sim \chi^2_{\varphi(q)}$ is independent of $E_{\text{bg}}(q) = E_{\text{AC}} - E_q \sim \chi^2_{N - 1 - \varphi(q)}$. Each repeating divisor $q \in D_{\text{rep}}(N)$ is tested via the leave-one-out variance ratio ($F$-statistic):

$$F_q = \frac{E_q / \varphi(q)}{(E_{\text{AC}} - E_q) / (N - 1 - \varphi(q))}, \qquad p_{\text{bonf}}(q) = \min\!\big(1.0,\; |D_{\text{rep}}| \cdot S_F(F_q;\, \varphi(q),\, N - 1 - \varphi(q))\big).$$

A dominant repeating period is reported (`periodicity_status = "detected"`) only when:
1. $D_{\text{rep}}(N) \neq \emptyset$ and $E_{\text{AC}} > 0$ (otherwise `"unavailable"`),
2. `periodic_energy_ratio >= 0.05` (`MIN_PERIODIC_ENERGY_RATIO`), and
3. At least one $q \in D_{\text{rep}}(N)$ achieves $p_{\text{bonf}}(q) \le 0.001$ (`EVIDENCE_ALPHA`).

Otherwise `periodicity_status = "inconclusive"` and `dominant_period = None`, `dominant_frequency_hz = None`.

### C. Three Periodicity Entropy Formulations Compared

1. **`raw_energy_entropy`** *(legacy)*: Shannon entropy over $p_q = E_q / E_{\text{AC}}$ across all $D_{\text{AC}}$, biased down by $\varphi(q)$ weighting on noise (`0.551` at $N=4096$).
2. **`dimension_normalized_entropy`** *(primary `periodicity_entropy`)*: Normalized Shannon entropy over per-DOF densities $\tilde{p}_q = \frac{E_q / \varphi(q)}{\sum_{r \in D_{\text{rep}}} E_r / \varphi(r)}$ across $D_{\text{rep}}(N)$ (`1.0` when prime/$D_{\text{rep}} = \emptyset$ and $E_{\text{AC}} > 0$). Maps white noise near `1.0` (`0.949`–`0.970`), pure tones to `0.000`, and prevents $S_N$ leakage from faking `0.0`.
3. **`reference_normalized_entropy` & `white_noise_kl_divergence`**: $1 - \min(1, D_{\text{KL}}(p \,\|\, w) / D_{\max})$ against the explicit white-noise prior $w_q = \varphi(q) / (N - 1)$ (`~1.000` on white noise).

> **Interpretation Caution:** Low entropy indicates concentration into fewer subspaces, **not** automatically a fault. Healthy synthetic signals dominated by a single shaft harmonic exhibit lower entropy (`0.009`) than impulsive/harmonic fault signals (`0.298`).

### D. Corrected `peak_to_mean_strength`
Replaced the full-$D_{\text{AC}}$ peak-to-mean ratio with the **isotropic-floor-normalized repeating strength**:

$$\text{peak\_to\_mean\_strength} = \frac{\max_{q \in D_{\text{rep}}} (E_q / \varphi(q))}{E_{\text{AC}} / (N - 1)}.$$

Both `repeating_peak_to_mean_strength` (intra-$D_{\text{rep}}$) and `raw_peak_to_mean_strength` (legacy) are preserved alongside raw/normalized/per-DOF/repeating/residual energy fields.

### E. Old vs. New Feature Behavior (`fs = 12000 Hz`)

| Case | Status (`new`) | `dominant_period` (`old -> new`) | `H_raw` | `H_dim` (`new`) | `H_ref` (`new`) | `rawP2M` (`old`) | `P2M` (`new`) |
|---|---|---|---:|---:|---:|---:|---:|
| `4096 white_noise` | `inconclusive` | `16 -> None` | `0.551` | `0.949` | `1.000` | `1.57` | `1.28` |
| `4096 pure q=64 (187.5 Hz)` | `detected` | `64 -> 64` | `0.000` | `0.000` | `0.417` | `12.00` | `127.97` |
| `4096 unsup 120 Hz (q=100)` | `inconclusive` | `512 -> None` | `0.018` | `0.628` | `0.921` | `11.62` | `0.03` |
| `4096 noisy q=64 (0 dB)` | `detected` | `64 -> 64` | `0.556` | `0.188` | `0.797` | `10.97` | `62.80` |
| `3600 white_noise` | `inconclusive` | `var -> None` | `0.719` | `0.970` | `0.998` | `2.63` | `2.72` |
| `3600 pure q=100 (120 Hz)` | `detected` | `100 -> 100` | `0.000` | `0.000` | `0.451` | `44.00` | `89.97` |
| `3600 multi (120+400 Hz)` | `detected` | `30 -> 30` *(E: `100`)* | `0.157` | `0.170` | `0.468` | `29.10` | `126.37` |
| `3600 unsup 137 Hz` | `inconclusive` | `90 -> None` | `0.047` | `0.336` | `0.852` | `29.86` | `1.17` |

*(For `3600 multi`, `dominant_energy_period = 100` and `dominant_statistical_period = 100` track the physically strongest `0.8`-amplitude `120 Hz` component while `dominant_period = 30` tracks highest per-DOF density `E_q / phi(q)`.)*

---

## 3. Composite-Window RPT (`composite.py`)

To analyze recordings like `N = 4096` without hardcoding `3600`:

1. **Dynamic Composite Candidate Generation:** Generates 7-smooth integers $2^a 3^b 5^c 7^d$ inside `[max(24, 0.45 * N), N]` (plus composite $N$).
2. **Two Explicit Modes (`selection_mode`):**
   - `blind_discovery`: Uses greedy set cover over repeating integer periods $q \in [2, Q_{\text{probe}}]$ weighted by sample retention $W / N$. On `N = 4096`, this automatically chooses `(3780, 3600, 4032, 3360)`—covering both $q = 100$ (`3600`) and $q = 64$ (`4032`).
   - `candidate_guided`: Targets exact multiples of supplied `candidate_periods` / `candidate_frequencies` (explicitly flagging non-integer or out-of-range periods).
3. **Sample Accounting & Overlap Control:** Sliding windows (default 50% overlap, tail-aligned when `cover_tail=True`) record `window_length`, `hop_length`, `window_count`, `analyzed_samples`, `excluded_samples`, `effective_independent_windows = analyzed_samples / W`, and `overlap_redundancy_factor`. Statistical F-tests evaluate window-averaged spectra conservatively against single-window DOF ($W - 1$) so overlapping samples never inflate evidence.

---

## 4. Controlled Experimental Validation (`N = 4096`, `fs = 12000 Hz`, Fixed Seeds)

Reproducible script: `backend/examples/ramanujan_phase3_experiments.py`

### Signal Class Comparison

| Signal Class | Full RPT (`status`, `q`, `Hdim`, `P2M`, ms) | Blind Composite RPT (`W`, `status`, `q`, `Hdim`, `P2M`, ms) | FFT (`f_dom`, ms) |
|---|---|---|---|
| `120Hz_pure` | `inconclusive`, `None`, `0.440`, `0.03`, `5.5 ms` | `W=3600`, `detected`, `100` (`120.0 Hz`), `0.000`, `89.97`, `166.2 ms` | `120.1 Hz`, `1.2 ms` |
| `187.5Hz_pure` | `detected`, `64` (`187.5 Hz`), `0.000`, `127.97`, `10.5 ms` | `W=4032`, `detected`, `64` (`187.5 Hz`), `0.000`, `125.97`, `187.5 ms` | `187.5 Hz`, `1.4 ms` |
| `multi_120+187.5` | `detected`, `64`, `0.003`, `35.91`, `9.4 ms` | `W=3600`, `detected`, `100`, `0.111`, `64.68`, `191.1 ms` | `120.1 Hz`, `1.2 ms` |
| `white_noise` | `inconclusive`, `None`, `0.954`, `2.03`, `4.8 ms` | `W=3780`, `inconclusive`, `None`, `0.966`, `3.15`, `145.1 ms` | `3585.9 Hz`, `1.3 ms` |
| `am_3000c_120m` | `detected`, `4` (`3000.0 Hz`), `0.000`, `1644.33`, `4.7 ms` | `W=4032`, `detected`, `4`, `0.006`, `1618.02`, `155.1 ms` | `3000.0 Hz`, `1.3 ms` |
| `fm_120c_40m` | `inconclusive`, `None`, `0.582`, `0.79`, `4.7 ms` | `W=3600`, `detected`, `75` (`160.0 Hz`), `0.386`, `28.33`, `159.4 ms` | `79.1 Hz`, `1.3 ms` |
| `impulsive_fault` | `detected`, `4`, `0.206`, `12.97`, `4.9 ms` | `W=3600`, `detected`, `100` (`120.0 Hz`), `0.483`, `79.32`, `158.4 ms` | `120.1 Hz`, `1.2 ms` |
| `healthy_synth` | `inconclusive`, `None`, `0.917`, `0.04`, `16.2 ms` | `W=3600`, `detected`, `100` (`120.0 Hz`), `0.009`, `89.34`, `152.2 ms` | `120.1 Hz`, `1.3 ms` |
| `fault_synth` | `inconclusive`, `None`, `0.460`, `1.99`, `5.3 ms` | `W=3600`, `detected`, `100` (`120.0 Hz`), `0.298`, `74.61`, `149.4 ms` | `120.1 Hz`, `1.3 ms` |

### SNR Detection Accuracy & False Positive Rate (20 Seeded Trials Each, `N = 4096`)

- **White-noise false positive rate (`status == "detected"`):** Full RPT = `0.00` (0/20), Blind Composite RPT = `0.00` (0/20).
- **`120.0 Hz` (`q = 100`, non-divisor of `4096`):**
  - `20 / 10 / 5 / 0 / -5 dB`: Full RPT = `0.00 / 0.00 / 0.00 / 0.00 / 0.00` (all honestly `inconclusive`) | Composite RPT = **`1.00 / 1.00 / 1.00 / 1.00 / 1.00`** | FFT = `1.00 / 1.00 / 1.00 / 1.00 / 1.00`.
- **`187.5 Hz` (`q = 64`, divisor of `4096`):**
  - `20 / 10 / 5 / 0 / -5 dB`: Full RPT = **`1.00 / 1.00 / 1.00 / 1.00 / 1.00`** | Composite RPT = **`1.00 / 1.00 / 1.00 / 1.00 / 1.00`** | FFT = `1.00 / 1.00 / 1.00 / 1.00 / 1.00`.

---

## 5. Remaining Assumptions & Unresolved Limitations

1. **Coprime Harmonic Aliasing (`fs / q` vs. Physical Frequency):** In subspace $S_q$, DFT bins $k$ with $\gcd(k, q) = 1$ all share period $q$ (not just $k = 1$). On `unsup_137Hz_nonint` ($87.59$ samples), bin $k = 46$ in $W = 4032$ shares $\gcd(46, 4032) = 2$, placing its 23rd-harmonic energy into $S_{2016}$ (`fs / 2016 = 6.0 Hz`), even though the physical tone is `137 Hz`. Thus `fs / q` represents the fundamental period frequency of $S_q$, whereas FFT remains better suited for continuous spectral frequency localization.
2. **Amplitude Modulation & Broadband Impulses:** AM signals peak at carrier period $q = 4$ (`3000 Hz`), not the `120 Hz` fault envelope, unless envelope demodulation is applied first.
3. **Windowed Computation Cost:** Blind multi-window RPT across 4 window lengths evaluates ~`140–190 ms` on `N = 4096` vs `~5 ms` for single full-length RPT and `~1.3 ms` for FFT.
4. **No Phase-4 Integration Yet:** Integration with `analysis.py`, `baseline.py`, `anomaly.py`, FastAPI endpoints, and React UI remains unstarted pending explicit approval.
