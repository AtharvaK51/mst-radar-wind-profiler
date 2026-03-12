# Physics Reference for MST Radar Wind Profiling

This document collects the physical principles, equations, and parameter derivations relevant to the MST radar wind retrieval implemented in this project.

---

## 1. MST Radar Fundamentals

### What Is an MST Radar?

An MST (Mesosphere-Stratosphere-Troposphere) radar is a high-power, phase-coherent VHF radar designed to probe the neutral atmosphere from ~1 km to ~100 km altitude. It detects weak backscatter from turbulence-induced fluctuations in the atmospheric refractive index.

### Scattering Mechanism

At VHF frequencies, the dominant scattering mechanism is **Bragg scattering** from atmospheric turbulence. The radar preferentially detects turbulent eddies at a scale size of half the radar wavelength:

```
L_Bragg = lambda / 2
```

For a 30 MHz radar: `L_Bragg = 10m / 2 = 5 m`
For a 53 MHz radar: `L_Bragg = 5.66m / 2 = 2.83 m`

These eddies are carried by the ambient wind field, so measuring their Doppler shift gives the wind velocity.

### Doppler Effect

When an atmospheric scatterer moves with radial velocity `V_r` relative to the radar, the returned echo has a Doppler frequency shift:

```
f_D = 2 * V_r / lambda
```

Rearranging: `V_r = lambda * f_D / 2`

The factor of 2 arises because the signal travels the radar-to-target path twice (out and back).

---

## 2. Radar Equation Parameters

### Range (Altitude) Determination

The range to a scattering volume is determined by the round-trip time delay:

```
R = c * t / 2
```

### Range Resolution

For an uncoded pulse of width `tau`:

```
delta_R = c * tau / 2
```

For a coded pulse with baud length `tau_b`:

```
delta_R = c * tau_b / 2
```

**Our radar** (coded, baud=1 µs): `delta_R = 3×10^8 × 1×10^-6 / 2 = 150 m`

### Maximum Unambiguous Range

Determined by the inter-pulse period (IPP):

```
R_max = c * IPP / 2
```

**Our radar** (IPP=160 µs): `R_max = 3×10^8 × 160×10^-6 / 2 = 24 km`

### Pulse Repetition Frequency (PRF)

```
PRF = 1 / IPP
```

**Our radar**: `PRF = 1 / 160×10^-6 = 6,250 Hz`

---

## 3. Doppler Velocity Measurement

### Effective Sampling Time

After coherent integration of `ncoh` pulses:

```
t_sample = ncoh × IPP
```

**Our radar**: `t_sample = 256 × 160 µs = 40.96 ms`

### Effective PRF

```
PRF_eff = 1 / t_sample = PRF / ncoh
```

**Our radar**: `PRF_eff = 6250 / 256 = 24.414 Hz`

### Nyquist (Maximum Unambiguous) Velocity

```
V_max = lambda / (4 × t_sample) = lambda × PRF_eff / 4
```

**Our radar**: `V_max = 10 / (4 × 0.04096) = 61.04 m/s`

This means velocities in the range [-61.04, +61.04] m/s can be measured without aliasing.

### Velocity Resolution

```
delta_V = 2 × V_max / nfft
```

**Our radar**: `delta_V = 2 × 61.04 / 256 = 0.477 m/s per bin`

---

## 4. Pulse Compression (Coded Pulses)

### Why Code the Pulse?

There is a fundamental trade-off between:
- **Range resolution** — requires short pulses (`delta_R = c*tau/2`)
- **Average power** — requires long pulses (more energy per pulse)

Pulse compression resolves this by transmitting a long pulse (8 µs in our case) that is phase-coded with shorter sub-pulses (1 µs bauds). On reception, a matched filter (decoder) cross-correlates the received signal with the code, compressing the 8 µs pulse into a 1 µs resolution element.

### Complementary Codes

The AIR system uses complementary code pairs. When the decoded outputs from both codes in a pair are summed, the range sidelobes cancel perfectly. This is critical for MST radars because:
- Strong echoes from the lower troposphere would create sidelobes at higher altitudes
- These sidelobes could mask the weak mesospheric echoes
- Perfect sidelobe cancellation eliminates this contamination

### In Our Data

```
cflg = 1        → coded pulse
baud_length = 1  → 1 µs baud
pwd = 8          → 8 µs total pulse (8 bauds)

Compression ratio: pwd / baud = 8:1
Range resolution: c × 1µs / 2 = 150 m  (NOT c × 8µs / 2 = 1200 m)
```

---

## 5. Doppler Beam Swinging (DBS)

### The Measurement Problem

A single radar beam measures only the **line-of-sight** (radial) component of the wind vector. To recover the full 3D wind (U, V, W), multiple beam directions are needed.

### 5-Beam Geometry

```
                N (θ=10°)
                |
                |
    W (θ=10°) --+-- E (θ=10°)
                |
                |
                S (θ=10°)

          Z (θ=0°, vertical)
```

The zenith angle θ = 10° for all off-zenith beams (confirmed by beam names "East10", "West10", etc. in the reference specification).

### Radial Velocity Projections

For a beam pointing in direction (θ, φ), the measured radial velocity is:

```
V_r = U×sin(θ)×sin(φ) + V×sin(θ)×cos(φ) + W×cos(θ)
```

where:
- U = zonal (east-west) wind component
- V = meridional (north-south) wind component
- W = vertical wind component
- θ = zenith angle (10° for off-zenith, 0° for vertical)
- φ = azimuth angle (0°=N, 90°=E, 180°=S, 270°=W)

### Solving for U, V, W

For the symmetric 5-beam configuration:

**East beam** (θ=10°, φ=90°):  `V_E = U×sin(10°) + W×cos(10°)`
**West beam** (θ=10°, φ=270°): `V_W = -U×sin(10°) + W×cos(10°)`
**North beam** (θ=10°, φ=0°):  `V_N = V×sin(10°) + W×cos(10°)`
**South beam** (θ=10°, φ=180°):`V_S = -V×sin(10°) + W×cos(10°)`
**Zenith beam** (θ=0°):        `V_Z = W`

From East - West: `V_E - V_W = 2U×sin(10°)` → `U = (V_E - V_W) / (2×sin(10°))`

With the NARL sign convention (positive radial = toward radar):

```
U = -(V_E - V_W) / (2×sin(θ))     [positive = eastward]
V = -(V_N - V_S) / (2×sin(θ))     [positive = northward]
W = V_Z                             [positive = upward]
```

### DBS Assumptions

The DBS technique assumes:
1. **Horizontal homogeneity** — the wind field is uniform across the area sampled by the different beams at each altitude
2. **Temporal stationarity** — the wind doesn't change significantly during one scan cycle (~1-2 minutes)

At 10 km altitude with θ=10°, the horizontal separation between opposing beams is:
```
d = 2 × 10 km × tan(10°) = 3.5 km
```

This means the DBS assumption requires horizontal wind uniformity over ~3.5 km — generally valid for large-scale winds but potentially violated during convective events.

### Amplification Factor

```
1 / (2 × sin(10°)) = 1 / (2 × 0.1736) = 2.880
```

Any error in the radial velocity measurement is amplified by this factor when computing U and V. At θ=10°, a 1 m/s error in radial velocity becomes a 2.88 m/s error in horizontal wind. This is why:
- Small zenith angles give poor horizontal wind accuracy
- Large zenith angles improve U/V accuracy but increase the horizontal spacing (violating homogeneity)
- θ=10° is a standard compromise

---

## 6. Signal-to-Noise Ratio (SNR)

### Definition

```
SNR = Signal Power / Noise Power = M0 / (N × L)
```

where:
- M0 = zeroth spectral moment (total signal power above noise)
- N = number of FFT bins (256)
- L = noise level per bin (from Hildebrand-Sekhon)

In decibels:
```
SNR_dB = 10 × log10(M0 / (N × L))
```

### Typical Values for Our Data

| Altitude Region | SNR Range | Physical Reason |
|-----------------|-----------|-----------------|
| Troposphere (1.5-10 km) | 15-25 dB | Strong turbulence, moisture gradients |
| Tropopause (~12 km) | 20-28 dB | Temperature inversion creates sharp refractivity gradient |
| Stratosphere (12-18 km) | 10-20 dB | Less turbulence, but still detectable |
| Upper stratosphere (>18 km) | 2-10 dB | Approaching detection limit |

### SNR and Wind Accuracy

The standard deviation of the mean Doppler velocity estimate depends on SNR and spectral width:

```
σ_v ∝ (delta_V × spectral_width) / sqrt(M × SNR)
```

where M is the number of incoherent averages. Higher SNR = better velocity accuracy.

---

## 7. Atmospheric Context

### Altitude Regions Covered

```
1.5 - 2 km:   Atmospheric Boundary Layer (ABL)
2 - 12 km:    Free troposphere
12 - 17 km:   Tropopause region (tropical tropopause ~16-17 km)
17 - 22 km:   Lower stratosphere
```

### Expected Wind Characteristics

| Region | U, V (horizontal) | W (vertical) |
|--------|-------------------|--------------|
| ABL | 1-10 m/s, variable | < 1 m/s |
| Troposphere | 5-30 m/s, jet streams up to 50 m/s | < 1 m/s typically |
| Tropopause | Strong jets possible | Near zero |
| Stratosphere | 10-40 m/s, quasi-biennial oscillation | < 0.5 m/s |

### Why W Should Be Near Zero

Over time scales of minutes (one scan cycle), the vertical velocity in the free atmosphere is typically very small because:
1. Large-scale vertical motions are ~cm/s (too slow for Doppler measurement)
2. Gravity waves can produce W of 0.1-1 m/s but average out
3. Convective updrafts can be large (>10 m/s) but are localized

The near-zero mean W across scan cycles is the strongest self-consistency check for the wind retrieval pipeline.

---

## 8. Parameter Summary Table

| Parameter | Symbol | Value | Unit |
|-----------|--------|-------|------|
| Radar frequency | f | 30 | MHz |
| Wavelength | λ | 10.0 | m |
| Speed of light | c | 3×10^8 | m/s |
| Inter-pulse period | IPP | 160 | µs |
| Pulse width | τ | 8 | µs |
| Baud length | τ_b | 1 | µs |
| Coherent integrations | N_coh | 256 | — |
| Incoherent integrations | N_icoh | 4 | — |
| FFT points | N_fft | 256 | — |
| Range bins | N_rgb | 140 | — |
| Window offset | w1start | 10 | bins |
| DBS zenith angle | θ | 10 | degrees |
| Effective sample time | t_s | 40.96 | ms |
| Effective PRF | PRF_eff | 24.41 | Hz |
| Nyquist velocity | V_max | ±61.04 | m/s |
| Velocity resolution | δV | 0.477 | m/s |
| Range resolution | δR | 150 | m |
| Maximum range | R_max | 24 | km |
| First gate height | h_min | 1.50 | km |
| Last gate height | h_max | 22.35 | km |
| Bragg scale | L_B | 5.0 | m |
