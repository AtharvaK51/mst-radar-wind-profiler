# Knowledge Gained from Research Papers

This document summarizes the key knowledge extracted from each research paper in the project, what was learned, and how it informed the implementation.

---

## 1. Sudharani 2015 — "Estimation of MST Radar Parameters Using Signal Processing Techniques" (85_22_Estimation.pdf)

**Relevance: PRIMARY ALGORITHMIC REFERENCE**

### What This Paper Contains

This is a thesis/report on wind parameter estimation from the Indian MST Radar at Gadanki (53 MHz). It presents:
- The complete signal processing pipeline (Figure 1.2) from raw I/Q to wind vectors
- The Hildebrand-Sekhon noise estimation algorithm in full step-by-step detail
- Spectral moment formulas (M0, M1, M2)
- DBS wind vector computation (least-squares form)
- A proposed wavelet-based denoising improvement over the standard method
- Validation results comparing denoised vs. standard processing

### Key Figures

- **Figure 1.1**: Block diagram of signal processor showing I/Q channels → ADC → Decoder → Coherent Integrator → CPU
- **Figure 1.2**: Complete processing chain — the blueprint for our implementation:
  ```
  I/Q Channels → Decoder → Coherent Integrator → Normalization → Windowing →
  Fourier Analysis → Power Spectrum → Incoherent Averaging → Spectrum Cleaning →
  Noise Level Estimation → Moments → U/V/W
  ```

### Algorithms Extracted

1. **Hildebrand-Sekhon** (Section 2.6) — Full 6-step algorithm with the R > 1 criterion. This was implemented verbatim in `estimate_noise_hildebrand_sekhon()`.

2. **Incoherent Averaging** — `P_i = (1/m) * sum(P_ik)` where m=nicoh and P is POWER (not I/Q). This corrected our original averaging bug.

3. **Spectral Moments** — M0 for total power, with SNR = 10*log10(M0/(N*L)). The paper focuses primarily on M0 for SNR calculation; M1 and M2 formulas are implied by the standard definitions.

4. **DBS Wind Formulas** — Least-squares matrix form for general beam configurations. Our simplified 5-beam symmetric formulas are the analytical solution to this system.

### What We Learned

- The **order of operations matters**: FFT first, THEN power, THEN average. The original code did it wrong (average I/Q, then FFT, then power).
- Noise estimation must happen on **linear** power spectra, not dB. Log transformation would distort the noise statistics.
- The wavelet denoising proposed by Sudharani is an enhancement for future work — the standard Hildebrand-Sekhon method is sufficient for the basic pipeline.
- At high altitudes (>10 km), SNR drops significantly, making noise estimation and denoising increasingly important.

---

## 2. Conference Paper (conference_101719.tex) — IEEE Format Survey

**"Signal Processing and Visualization Techniques for Atmospheric MST Radar Data: A Literature Survey"**
*Authors: Atharva Kothawade, Sarvesh Rajoba (our own paper)*

### What This Paper Contains

A comprehensive literature survey covering 25 key papers spanning 5 decades (1974-2019) of MST radar development. Organized into:
- Historical development (Woodman & Guillen 1974 → modern phased arrays)
- Signal processing techniques (spectral analysis, noise estimation)
- Atmospheric dynamics studies (gravity waves, turbulence)
- Ionospheric applications
- Comparative analysis table of all 25 papers

### Key Knowledge Extracted

1. **Processing pipeline is standardized**: Section IV confirms that the fundamental pipeline (coherent integration → FFT → noise estimation → moments → wind synthesis) has been "remarkably robust across diverse radar systems and observational conditions." Our implementation follows this standard.

2. **Doppler-velocity relationship**: Equation (1): `v_r = lambda * f_d / 2`. This is the fundamental conversion from Doppler frequency shift to radial velocity.

3. **The Hildebrand-Sekhon method** is described as the exemplar of the shift toward "reproducible, standardized processing." Our choice to implement it is validated.

4. **Persistent challenges** identified:
   - Weak signal detection at mesospheric altitudes (matches our high-altitude noise issue)
   - Clutter mitigation from meteor trails (not addressed in our implementation — future work)
   - Spectral width interpretation (beam broadening vs. turbulence — our M2 includes both effects)

5. **Future directions** mentioned:
   - Machine learning for echo classification
   - Real-time processing and cloud-based visualization
   - Multi-platform data integration

### Table I: Comparative Analysis

The 25-paper comparison table traces the progression from basic Doppler spectral analysis (Woodman 1974) through sophisticated multi-parameter estimation. Key observation: virtually all systems use the same core FFT → moments → DBS pipeline, validating our approach.

---

## 3. Springer Paper (springer_survey_paper.tex) — Expanded Survey

Same content as the IEEE paper but with additional sections:

### Extra Content Not in IEEE Version

1. **Fundamentals of Atmospheric Radar** — Explains the physical basis of MST radar:
   - Scattering from turbulence-induced refractive index fluctuations
   - Most efficient scattering at half-wavelength scale (3m for 53 MHz, 5m for 30 MHz)
   - The clear-air return is NOT from discrete targets but from distributed volume scattering

2. **AIR System Description** — Detailed specs of the Advanced Indian MST Radar:
   - 1,024-element active phased array at 53 MHz
   - 1 kW per TR unit, total peak power 1.024 MW
   - 37 dBi antenna gain, 2.2 deg beamwidth
   - Range resolution down to 37.5 m (with 0.25 us baud length)
   - Full azimuthal beam steering (0-360 deg)

3. **DBS Technique Detail** — More thorough explanation of how 5-beam measurements resolve 3D wind vectors.

### What We Learned

- The 30 MHz radar we're processing is the **predecessor** to the AIR (53 MHz). The data format (WT-MCRSP-3.0) is shared between the two systems, but parameters differ.
- The AIR can achieve 37.5m range resolution with 0.25 us baud length. Our 30 MHz data has 150m resolution with 1 us baud — coarser but still scientifically useful.
- The "DBS_CMO_8_160" comment in our file headers likely means: DBS mode, CMO location code, 8 us pulse width, 160 us IPP.

---

## 4. Stage I Project Report (report.txt)

**"Python Visualizer for MST Radar"**
*Authors: Atharva Kothawade, Sarvesh Rajoba*

### What This Report Contains

The complete Stage I report documenting:
- Chapter 1: Introduction, AIR background, literature survey, problem definition
- Chapter 2: Fundamentals of atmospheric radar (DBS explained)
- Chapter 3: Signal processing methodology (full pipeline description)
- Chapter 4: Progress — FFT validation with simulated signals
- Chapter 5: Conclusions
- Chapter 6: Future plan (the plan we've now implemented)

### Key Claims from the Report

1. **Abstract claims**: "R > 0.95 correlation and <3.1 m/s RMSE against reference data" — these are TARGET metrics that the current implementation can validate against reference UVW data.

2. **Chapter 3** provides the clearest description of the processing chain, matching Sudharani's pipeline exactly:
   ```
   I/Q → Coherent Integration → FFT → Power Spectrum →
   Incoherent Averaging → DC/Clutter Removal →
   Hildebrand-Sekhon Noise Est. → Noise Subtraction →
   M0, M1, M2 → DBS → U, V, W
   ```

3. **Chapter 6 (Future Plan)** lists exactly the steps we implemented:
   - Ingest real radar data ✓
   - Implement data cleaning (Hildebrand-Sekhon + DC removal) ✓
   - Calculate spectral moments ✓
   - Compute wind vectors (U, V, W) ✓
   - Develop visualization module ✓

4. **Chapter 4**: Stage I only validated FFT on a simulated composite signal (3 sine waves). The Stage II work (our implementation) takes this to real radar data.

### What We Learned

The report confirmed that the project scope was always intended to cover the full L2 pipeline. The Stage I work was foundational (literature survey + FFT validation), and Stage II (what we've implemented) is the actual radar data processing.

---

## 5. MST_Radar_Plotter_SPEC.md — NARL Facility Specification

### What This Contains

The operational specification document from NARL for processing and plotting MST radar ASCII data. This is the **facility's own document**, not a research paper.

### Critical Information Extracted

1. **DBS formulas with sign convention** — This was the authoritative source for the negative sign:
   ```
   U = -(V_east - V_west) / (2 * sin(theta))
   V = -(V_north - V_south) / (2 * sin(theta))
   W = V_zenith
   ```

2. **Beam names**: East10, West10, North10, South10, Zenith — confirming θ=10° for all off-zenith beams.

3. **ASCII file format**: Header block + 4-column data (HEIGHT, SNR/ZONAL, VELOCITY/MERIDIONAL, WIDTH/VERTICAL). Our `write_uvw_ascii()` matches this format.

4. **Height range**: 1.50 to 21.30 km in 0.15 km steps — validating our corrected range resolution.

---

## 6. Reference UVW ASCII File (02082024_170514UVW3.ascii)

### What This Is

An actual L2 output file from the NARL processing software, dated August 2, 2024. This serves as a **format reference** and **sanity check** for our output.

### Key Data Points

```
Header says: 133 range bins, 256 FFT, 256 ncoh, 4 nicoh, IPP=160us, pwd=8us, 5 beams
Height range: 1.50 to 21.30 km (step = 0.15 km)
```

### Value Ranges (from 4 scan cycles, 532 data points)

| Component | Min | Max | Mean | Physical Meaning |
|-----------|-----|-----|------|-----------------|
| U (zonal) | -53 | +21 | -8.9 m/s | Predominantly westward flow |
| V (meridional) | -29 | +30 | -1.5 m/s | Roughly balanced |
| W (vertical) | -3.2 | +3.0 | ~0 m/s | Near-zero mean (correct physics) |
| Wind speed | 0.15 | 53.8 | ~10 m/s | Dominated by U component |

### Comparison with Our Results

Our `3AU2022SHT1.r4` file is from a DIFFERENT date (Aug 2022) and a DIFFERENT radar (30 MHz vs 53 MHz), so exact value matching is not expected. However:

- **Height range**: Ours is 1.50-22.35 km vs reference 1.50-21.30 km ✓ (different nrgb)
- **W near zero**: Our W values are small in troposphere (< 1 m/s typically) ✓
- **U and V magnitude**: Our low-altitude values are in the 0-10 m/s range ✓
- **Output format**: Header + 4-column data matches ✓

---

## Summary: What the Papers Taught Us

| Concept | Source | Impact on Implementation |
|---------|--------|------------------------|
| Processing pipeline order | Sudharani, Report Ch.3 | Structured our code into the correct sequence |
| Incoherent averaging (POWER not I/Q) | Sudharani Sec 2.5 | Fixed the critical averaging bug |
| Hildebrand-Sekhon algorithm | Sudharani Sec 2.6 | Implemented as `estimate_noise_hildebrand_sekhon()` |
| Spectral moments (M0, M1, M2) | Sudharani, Report Ch.3 | Implemented in `compute_spectral_moments()` |
| DBS formulas with negative sign | MST_Radar_Plotter_SPEC.md | Implemented in `compute_uvw()` |
| Coded pulse range resolution | Report Ch.2, AIR specs | Fixed the range resolution bug (pwd→baud) |
| Reference output format | 02082024_170514UVW3.ascii | Matched in `write_uvw_ascii()` |
| Physical validation criteria | Survey papers, reference data | W~0, heights 1.5-22 km, reasonable velocities |
