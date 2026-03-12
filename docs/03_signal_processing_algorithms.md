# Signal Processing Algorithms: Theory and Implementation

## Sources

The algorithms implemented in this project are drawn from:

1. **Sudharani 2015** ("Estimation of MST Radar Parameters Using Signal Processing Techniques") — Primary algorithmic reference
2. **Hildebrand & Sekhon 1974** — Original noise estimation paper (cited in Sudharani and in our survey papers)
3. **V.K. Anandan** — Signal detection and processing techniques for atmospheric radars (NARL workshop proceedings)
4. **MST_Radar_Plotter_SPEC.md** — DBS wind formulas with sign convention (from the NARL facility)
5. **Our survey papers** (conference_101719.tex, springer_survey_paper.tex) — Literature review confirming the standard processing pipeline

---

## 1. Complete Processing Pipeline

The pipeline follows the standard MST radar data processing chain, as described in Sudharani 2015 (Figure 1.2) and our survey paper (Section IV):

```
I/Q Data (raw complex samples)
    │
    ├── Already done in hardware:
    │   ├── ADC sampling
    │   ├── Pulse decoding (matched filter for complementary codes)
    │   └── Coherent integration (256 pulses averaged)
    │
    ▼
Stored in .r4 file as int32 I/Q pairs
    │
    ▼ read_radar_beam()
Complex array: (nicoh=4, nfft=256, nrgb=140)
    │
    ▼ perform_fft()
FFT per nicoh group → |FFT|² → Average power spectra
Power spectrum: (256, 140) — LINEAR scale
    │
    ▼ remove_dc_clutter()
Interpolate zero-Doppler bins to remove ground clutter
    │
    ▼ compute_spectral_moments()
    ├── estimate_noise_hildebrand_sekhon() per range bin
    ├── Noise subtraction
    ├── Signal region identification
    ├── M0 (zeroth moment → SNR)
    ├── M1 (first moment → radial velocity)
    └── M2 (second moment → spectral width)
    │
    ▼ compute_uvw()
DBS formula combining 5 beam radial velocities → U, V, W
    │
    ▼ apply_snr_filter()
Mask bins where any beam's SNR < threshold
    │
    ▼ Output
Wind profiles (plots) + ASCII files
```

---

## 2. Incoherent Averaging (Spectral Averaging)

### Theory (from Sudharani Section 2.5 and our report Section 3.3)

Incoherent averaging improves the **detectability** of the Doppler spectrum by reducing the statistical variance of power spectral estimates. Unlike coherent integration (which adds complex I/Q data and preserves phase), incoherent averaging operates on **power** (magnitude-squared) and discards phase information.

### Mathematical Formulation

For `m` incoherent integrations (nicoh groups):

```
P_avg(f) = (1/m) * sum_{k=1}^{m} |FFT_k(f)|^2
```

where `FFT_k(f)` is the complex FFT output of the k-th group at frequency bin f.

### Why the Original Code Was Wrong

The original `perform_fft()` averaged I/Q data (complex domain) across nicoh groups, then applied a single FFT:

```python
# OLD (WRONG): Coherent averaging across nicoh groups
avg_iq = np.mean(beam_data, axis=0)  # averages complex I/Q
fft_result = np.fft.fft(avg_iq, ...)
power_db = 10 * np.log10(|fft_result|^2)
```

This is **coherent** averaging, not incoherent. It:
- Destroys information about spectral variance
- Can cancel out real signals if there's any phase drift between groups
- Produces a single spectrum with no variance reduction benefit

### Corrected Implementation

```python
# NEW (CORRECT): Incoherent averaging
power_sum = zeros((nfft, nrgb))
for k in range(nicoh):
    fft_result = fft(beam_data[k], ...)  # FFT each group independently
    fft_result = fftshift(fft_result)
    power_sum += |fft_result|^2          # accumulate POWER
power = power_sum / nicoh                # average POWER
```

### Effect

Incoherent averaging with m=4 reduces spectral variance by a factor of 4, making the noise floor smoother and signal peaks more distinct. The detectability improvement is proportional to sqrt(m).

---

## 3. DC Clutter Removal

### Theory (from Sudharani and our report Section 3.5)

Stationary targets (ground, buildings, towers) produce strong radar echoes at exactly zero Doppler frequency. After FFT and fftshift, this DC component appears at the center bin (index N/2). It can be orders of magnitude stronger than the atmospheric signal and must be removed to avoid biasing moment estimates.

### Implementation

Replace the central `n_bins` (default 3) of the spectrum with interpolated values:

```python
center = nfft // 2          # = 128 for 256-point FFT
lo = center - half - 1      # left neighbor
hi = center + half + 1      # right neighbor

for each range bin:
    spectrum[center-half : center+half+1] = (spectrum[lo] + spectrum[hi]) / 2
```

### Why 3 Bins?

The DC component can spread into adjacent bins due to:
- Spectral leakage from the rectangular window (no windowing applied, `nwin=0`)
- Slight receiver DC offsets
- Slow-moving near-ground targets

Using 3 bins (center +/- 1) provides a conservative removal without discarding too much spectral information.

---

## 4. Hildebrand-Sekhon Noise Estimation

### Theory (from Hildebrand & Sekhon 1974, detailed in Sudharani Section 2.6)

This is the standard **objective** method for estimating the noise floor in a Doppler power spectrum. It exploits the statistical property that white noise has a known relationship between its mean and variance: for an exponentially distributed variable (which is what power spectral density of white noise follows), `variance = mean^2 / M`, where M is the number of independent samples averaged.

### Algorithm (Step by Step)

Given a power spectrum `P[0..N-1]` for one range bin, with `M = navg = nicoh = 4` incoherent averages:

**Step 1:** Sort the spectrum in ascending order to form `A[0..N-1]` where `A[i] <= A[j]` for `i < j`.

**Step 2:** Iterate through the sorted values, maintaining running statistics:

```
for n = 0, 1, ..., N-1:
    running_sum += A[n]
    running_sum_sq += A[n]^2

    mean_n = running_sum / (n + 1)
    var_n  = running_sum_sq / (n + 1) - mean_n^2

    if var_n > 0:
        R_n = mean_n^2 / (var_n * M)

        if R_n > 1.0:
            → Noise level = mean of values A[0..n-1]
            → STOP
```

**Step 3:** If no `R_n > 1` is found, the entire spectrum is noise. Noise level = mean of all values.

### Intuition

- By sorting from smallest to largest, we start with the "quietest" parts of the spectrum (most likely pure noise).
- As we include progressively louder bins, we track whether the accumulated values are still consistent with white noise statistics.
- White noise has `R = mean^2 / (var * M) = 1` exactly. When we start including signal bins (which are louder than noise), the variance increases disproportionately, pushing R above 1.
- The threshold `R > 1` is the theoretical boundary: values below belong to noise, values above contain signal.

### Why Per-Range-Bin?

The noise floor can vary with altitude (range bin) because:
- Receiver gain may vary
- Atmospheric absorption varies with altitude
- Different range bins may have different interference characteristics

Computing noise independently for each range bin produces the most accurate estimates.

---

## 5. Spectral Moments

### Theory (from Sudharani and our survey papers)

After noise subtraction, three moments characterize the cleaned spectrum. These are computed only over the **signal region** — the contiguous set of bins around the spectral peak where the noise-subtracted power is positive.

### Signal Region Identification

```
1. Subtract noise level from entire spectrum: signal[i] = max(P[i] - noise, 0)
2. Find peak index: i_peak = argmax(signal)
3. Expand outward from peak:
   - lo: decrease from i_peak while signal[lo-1] > 0
   - hi: increase from i_peak while signal[hi+1] > 0
4. Signal region = signal[lo : hi+1]
```

### Zeroth Moment (M0) — Total Power

```
M0 = sum(signal[lo : hi+1])
```

This is the total signal power above the noise floor. Used to compute SNR:

```
SNR = 10 * log10(M0 / (N * noise_level))    [in dB]
```

where N is the total number of FFT bins (256).

### First Moment (M1) — Mean Radial Velocity

```
M1 = sum(v[i] * signal[i]) / M0    for i in [lo, hi]
```

This is the power-weighted mean velocity — the "center of mass" of the signal in velocity space. It gives the line-of-sight (radial) velocity of the atmospheric scatterers at that altitude.

The velocity axis `v[i]` maps FFT bins to physical velocity:

```
v[i] = -v_max + i * (2 * v_max / nfft)
```

where `v_max = lambda / (4 * t_sample) = 61.04 m/s`.

### Second Moment (M2) — Spectral Width

```
M2 = sqrt(sum((v[i] - M1)^2 * signal[i]) / M0)    for i in [lo, hi]
```

This is the power-weighted standard deviation of velocity — the "spread" of the signal. It includes contributions from:
- Turbulence within the radar sampling volume
- Wind shear within the range gate
- Beam-broadening effects

Typical values: 0.5-5 m/s in the troposphere.

---

## 6. Doppler Beam Swinging (DBS) Wind Formulas

### Theory (from our survey papers and MST_Radar_Plotter_SPEC.md)

A single radar beam measures only the **radial** (line-of-sight) velocity — the projection of the 3D wind vector onto the beam direction. To recover all three wind components, the DBS technique steers the beam to at least 3 (typically 5) non-coplanar directions.

### 5-Beam Geometry

```
          North (θ=10° off zenith)
            │
            │
  West ─────┼───── East    (all at θ=10° off zenith)
            │
            │
          South

      Zenith (θ=0°, straight up)
```

Each off-zenith beam measures:
```
V_radial = U*sin(θ)*cos(φ) + V*sin(θ)*sin(φ) + W*cos(θ)
```

where φ is the azimuth angle (0°=North, 90°=East, etc.).

### Simplified DBS Formulas (Symmetric 5-Beam)

For the symmetric configuration with θ=10° for all off-zenith beams:

```
U = -(V_east - V_west) / (2 * sin(θ))         Zonal wind
V = -(V_north - V_south) / (2 * sin(θ))       Meridional wind
W = V_zenith                                    Vertical wind
Wind Speed = sqrt(U^2 + V^2)                   Horizontal wind speed
```

### The Negative Sign

The **negative sign** in the U and V formulas is the convention from NARL's own specification document (MST_Radar_Plotter_SPEC.md). It arises from the sign convention where:
- Positive radial velocity = motion **toward** the radar (downward component for off-zenith beams)
- Positive U = eastward wind
- An eastward wind produces a positive radial velocity on the **west** beam (wind component toward radar) and negative on the **east** beam

### Amplification Factor

```
1 / (2 * sin(10°)) = 1 / (2 * 0.1736) = 2.88
```

This means any noise in the off-zenith radial velocity measurements is amplified by ~2.88x when converted to horizontal winds. This is why high-altitude bins (where SNR is low) can show unreasonably large U and V values.

### Least-Squares Generalization

For non-symmetric beam configurations or when more than 5 beams are available, the general least-squares solution (from Sudharani Section 3.6) is:

```
[U]     [A^T A]^(-1)  [A^T V_r]
[V]  =
[W]

where A is the matrix of direction cosines for each beam.
```

The simplified DBS formulas above are algebraically equivalent to this least-squares solution for the symmetric 5-beam case.

---

## 7. SNR-Based Quality Control

### Implementation

After computing U, V, W, a quality filter masks altitude bins where **any** beam's SNR falls below a threshold:

```python
mask = True for all bins
for each beam in [east, west, zenith, north, south]:
    mask &= (SNR[beam] >= threshold_db) & ~isnan(SNR[beam])

winds[~mask] = NaN  # mark as invalid
```

### Threshold Selection

The default threshold is `-10 dB`. For the 3AU2022SHT1.r4 data, all zenith bins have SNR > 2 dB, so the filter primarily acts on the off-zenith beams at the highest altitudes (>18 km).

A higher threshold (e.g., 0 dB or 3 dB) would reject more noisy high-altitude data at the cost of reduced height coverage.
