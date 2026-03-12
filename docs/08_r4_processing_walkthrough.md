# How a .r4 File Gets Processed: End-to-End Walkthrough

This document traces the complete journey of raw binary radar data from disk to wind profiles. It's written as a practical guide for understanding the data flow — useful if you're building a webapp or any interface around this pipeline.

---

## The Big Picture

```
┌─────────────┐     ┌──────────┐     ┌───────────┐     ┌──────────┐     ┌──────────┐
│  .r4 binary │────▶│  Read &  │────▶│  Spectral │────▶│   Wind   │────▶│  Output  │
│    file     │     │  Decode  │     │ Processing│     │ Retrieval│     │  & Plots │
└─────────────┘     └──────────┘     └───────────┘     └──────────┘     └──────────┘
   45 MB file       I/Q complex       Power spectra     U, V, W          PNG + ASCII
   165 blocks       arrays             + moments        wind vectors     per scan
```

The pipeline converts raw I/Q radar samples into atmospheric wind profiles (U, V, W) at each altitude. Here's every step in detail.

---

## Step 0: What's Inside the .r4 File

### Physical Layout

The `.r4` file is a flat binary file with **no file-level header** — instead, it's a sequence of fixed-size **blocks**, each with its own 128-byte header followed by raw data.

```
┌──────────────────────────────────────────┐
│ Block 0:  [128-byte header] [data blob]  │  ← East beam, scan 1, group 1
│ Block 1:  [128-byte header] [data blob]  │  ← East beam, scan 1, group 2
│ Block 2:  [128-byte header] [data blob]  │  ← East beam, scan 1, group 3
│ Block 3:  [128-byte header] [data blob]  │  ← East beam, scan 1, group 4
│ Block 4:  [128-byte header] [data blob]  │  ← West beam, scan 1, group 1
│ ...                                      │
│ Block 19: [128-byte header] [data blob]  │  ← South beam, scan 1, group 4
│ Block 20: [128-byte header] [data blob]  │  ← East beam, scan 2, group 1
│ ...                                      │
│ Block 164: ...                           │  ← Last block (scan 9, partial)
└──────────────────────────────────────────┘
```

**Key numbers for `3AU2022SHT1.r4`:**
- File size: 47,329,920 bytes
- Block size: 286,848 bytes (128 header + 286,720 data)
- Total blocks: 165
- Blocks per scan cycle: 20 (5 beams × 4 incoherent groups)
- Complete scan cycles: 8 (scan 9 is partial — only 5 blocks)

### The 128-Byte Block Header

Every block starts with a header containing radar operating parameters. The header is packed as **little-endian 16-bit signed integers** (`<h` in Python's `struct` module).

```
Offset  Field          Value (for our file)   What it means
──────  ─────          ────────────────────   ─────────────
0-1     radar_type     1                      1 = 30 MHz MST radar
2-3     baud_length    1                      1 µs sub-pulse (coded pulse)
4-5     nrgb           139                    Number of range gate bins
6-7     nfft           256                    FFT length (= time samples per group)
8-9     ncoh           256                    Coherent integrations (done in hardware)
10-11   nicoh          4                      Incoherent integration groups
12-13   ipp            160                    Inter-pulse period (160 µs)
14-15   pwd            8                      Pulse width (8 µs, but see baud_length)
16-17   cflg           1                      Coded pulse flag (1 = yes)
20-21   w1start        10                     Range window offset (10 bins)
40-41   nbeams         5                      Number of beam directions
42-43   beam           varies                 Beam ID for THIS block
44-45   scan_cycle     varies                 Scan cycle number for THIS block
```

The `beam` field tells you which direction this block's data came from:

| Beam ID | Direction | Role |
|---------|-----------|------|
| 6842    | East      | Used with West for zonal wind (U) |
| 7022    | West      | Used with East for zonal wind (U) |
| 1       | Zenith    | Direct vertical wind (W) |
| 6932    | North     | Used with South for meridional wind (V) |
| 7112    | South     | Used with North for meridional wind (V) |

### The Data Blob

After each 128-byte header comes the raw I/Q data:

- **Size**: `nfft × nrgb × 8` bytes = `256 × 139 × 8` = 286,720 bytes
- **Format**: `int32` values, laid out as `nfft` frames, each frame containing `nrgb` I-values followed by `nrgb` Q-values
- **I/Q**: In-phase and Quadrature components of the complex radar return signal

```
Frame 0: [I₀, I₁, ..., I₁₃₈, Q₀, Q₁, ..., Q₁₃₈]    ← 278 int32 values
Frame 1: [I₀, I₁, ..., I₁₃₈, Q₀, Q₁, ..., Q₁₃₈]
...
Frame 255: [I₀, I₁, ..., I₁₃₈, Q₀, Q₁, ..., Q₁₃₈]
```

Each `I + jQ` value is one complex sample: one time-domain measurement at one range gate.

---

## Step 1: Scanning the File — `read_block_headers()`

**Purpose**: Build an index of every block in the file before reading any data.

**What it does**:
1. Read the first header to get `nfft` and `nrgb` (needed to compute block size)
2. Calculate `block_size = 128 + nfft × nrgb × 8`
3. Divide file size by block size to get the total number of blocks
4. Jump to each block boundary (`offset = i × block_size`) and parse its 128-byte header
5. Record each block's index, byte offset, beam ID/name, and scan cycle number

**Output**: A list of 165 block metadata dicts, like:
```python
[
    {'block_index': 0, 'offset': 0,      'beam_id': 6842, 'beam_name': 'east',   'scan_cycle': 1},
    {'block_index': 1, 'offset': 286848, 'beam_id': 6842, 'beam_name': 'east',   'scan_cycle': 1},
    ...
    {'block_index': 8, 'offset': 2294784,'beam_id': 1,    'beam_name': 'zenith', 'scan_cycle': 1},
    ...
]
```

**Why this matters**: The file interleaves data from all 5 beams across all scans. To process one beam from one scan, you need to know *which* blocks to read. This index makes that lookup fast.

---

## Step 2: Reading One Beam — `read_radar_beam()`

**Purpose**: Extract the raw complex I/Q data for a specific beam direction in a specific scan cycle.

**What it does**:
1. Call `read_block_headers()` to get the block index
2. Filter blocks matching the requested beam ID and scan cycle
3. Expect exactly `nicoh` (= 4) matching blocks
4. For each matching block:
   - Seek to `block_offset + 128` (skip the header)
   - Read `nfft × nrgb × 8` bytes
   - Parse as `int32` array, reshape to `(nfft, 2×nrgb)`
   - Split into I (first `nrgb` columns) and Q (next `nrgb` columns)
   - Combine into complex: `I + jQ`

**Output**: `beam_data` — a complex array of shape `(4, 256, 139)`:
- Axis 0: 4 incoherent integration groups
- Axis 1: 256 time samples (will become FFT bins)
- Axis 2: 139 range gates (altitudes)

Think of it as: **4 snapshots**, each containing **256 time-series samples** at **139 altitudes**.

---

## Step 3: FFT + Incoherent Averaging — `perform_fft()`

**Purpose**: Convert time-domain I/Q samples into Doppler power spectra, then average.

**What it does** (for each of the 4 nicoh groups independently):
1. **FFT**: Apply a 256-point FFT along the time axis (axis 0) at each range gate
   - This converts 256 time samples into 256 Doppler frequency bins
2. **fftshift**: Center the spectrum so zero Doppler is in the middle
3. **Power**: Compute `|FFT|²` — this gives the power spectrum

Then **average** the 4 power spectra element-wise. This is **incoherent averaging** — averaging power, not complex values, which reduces noise variance without destroying signal.

```
Group 1: time → FFT → |FFT|² → power₁(256, 139)
Group 2: time → FFT → |FFT|² → power₂(256, 139)
Group 3: time → FFT → |FFT|² → power₃(256, 139)
Group 4: time → FFT → |FFT|² → power₄(256, 139)
                                    ↓
                        average = (power₁ + power₂ + power₃ + power₄) / 4
```

**Output**: Power spectrum of shape `(256, 139)` — 256 Doppler velocity bins × 139 range gates.

**Why incoherent (not coherent) averaging?**
Coherent averaging (averaging complex I/Q before FFT) would cancel out signals that shifted phase between groups. Incoherent averaging preserves the signal while reducing noise by a factor of √4 = 2.

---

## Step 4: DC Clutter Removal — `remove_dc_clutter()`

**Purpose**: Remove the ground clutter spike at zero Doppler velocity.

**The problem**: Stationary objects (ground, buildings, mountains) return a strong signal at exactly zero Doppler shift. This creates a tall spike at the center of the spectrum that can overwhelm the atmospheric signal.

**What it does**:
1. Find the center bin of the spectrum (bin 128 for a 256-point FFT)
2. Take the 3 bins around center (bins 127, 128, 129)
3. Replace them with the average of the neighboring bins (126 and 130)

This is simple linear interpolation — it won't recover any atmospheric signal that was hidden under the clutter, but it prevents the clutter from corrupting noise estimation and moment calculations.

```
Before:                              After:
      │      ╷                             │
      │      │                             │
      │     ╭╯                             │   ╭──╮
      │  ╭──╯                              │  ╭╯  ╰╮
  ────┴──╯────────                     ────┴──╯─────╰────
     -v  0  +v                            -v  0  +v
         ↑ clutter spike                       ↑ interpolated
```

---

## Step 5: Noise Estimation — `estimate_noise_hildebrand_sekhon()`

**Purpose**: Determine the noise floor for each range gate, so we can separate signal from noise.

**The algorithm** (Hildebrand & Sekhon, 1974):

The key insight is: pure white noise has a specific statistical property — its variance scales predictably with its mean. Signal+noise violates this. The algorithm exploits this to find where the signal ends.

For each range gate (one column of the spectrum):
1. **Sort** all 256 power values in ascending order
2. **Accumulate** from the smallest value upward, tracking running mean and variance
3. At each step, compute: **R = mean² / (variance × navg)**
4. When **R > 1**, the latest added value was signal, not noise
5. The noise level = mean of all values *before* that point

```
Sorted power: [0.1, 0.2, 0.3, 0.5, 0.8, 1.2, ...., 50.0, 120.0]
               ├──── noise (R ≤ 1) ──────┤├───── signal (R > 1) ──┤
                                          ↑
                                    threshold found
```

**Output**: One noise level value per range gate — 139 values total.

---

## Step 6: Spectral Moments — `compute_spectral_moments()`

**Purpose**: Extract three physical quantities from each range gate's spectrum.

For each of the 139 range gates:

### 6a. Noise Subtraction
Subtract the noise floor (from Step 5) from every spectral bin. Clamp negatives to zero.

### 6b. Find the Signal Region
Starting from the peak bin, expand outward in both directions until the signal drops to zero. This defines a contiguous signal region.

```
Power after noise subtraction:

     ╭──╮
    ╭╯  ╰╮
  ──╯    ╰─────────────
    ↑      ↑
    lo     hi   ← signal region boundaries
```

### 6c. Compute the Three Moments

Within the signal region:

**M0 — Zeroth Moment (Total Signal Power → SNR)**
```
M0 = Σ signal[i]
SNR (dB) = 10 × log₁₀(M0 / (nfft × noise))
```
This is the signal-to-noise ratio. Higher SNR = more reliable measurement.

**M1 — First Moment (Mean Doppler Velocity)**
```
M1 = Σ (velocity[i] × signal[i]) / M0
```
This is the power-weighted average velocity — the **radial velocity** of the air along this beam direction. It tells you how fast the air is moving toward or away from the radar along this beam.

**M2 — Second Moment (Spectral Width)**
```
M2 = √(Σ ((velocity[i] - M1)² × signal[i]) / M0)
```
This is the spread of velocities — it indicates turbulence intensity. Wider spectrum = more turbulent air.

**Output** (per beam): Four arrays of shape `(139,)`:
- `snr_db`: Signal-to-noise ratio in dB
- `radial_velocity`: Mean Doppler velocity in m/s
- `spectral_width`: Turbulence indicator in m/s
- `noise_level`: Noise floor in linear power units

---

## Step 7: Repeat for All 5 Beams

Steps 2–6 run once per beam direction. For one complete scan cycle, we process:

| Beam      | What we get                        |
|-----------|------------------------------------|
| East      | Radial velocity V_east at 139 heights  |
| West      | Radial velocity V_west at 139 heights  |
| Zenith    | Radial velocity V_zenith at 139 heights|
| North     | Radial velocity V_north at 139 heights |
| South     | Radial velocity V_south at 139 heights |

Each radial velocity is the wind speed **along that beam's line of sight** — not the actual horizontal/vertical wind. That's what the next step computes.

---

## Step 8: DBS Wind Retrieval — `compute_uvw()`

**Purpose**: Convert 5 radial (line-of-sight) velocities into 3 Cartesian wind components.

### The Geometry

The radar has 5 beams. The zenith beam points straight up. The other 4 are tilted 10° off-zenith:

```
            North (θ=10°)
               ╱
              ╱
West ────── Zenith ────── East
              ╲
               ╲
            South (θ=10°)
```

Each off-zenith beam sees a **mixture** of horizontal and vertical wind. For example, the East beam (tilted 10° east of vertical) measures:

```
V_east = U × sin(θ) + W × cos(θ)
```

where U is the eastward wind and W is the vertical wind.

### The DBS Formulas

By taking **differences** of opposing beams, the vertical component cancels out:

```
V_east - V_west = U×sin(θ) + W×cos(θ) - (-U×sin(θ) + W×cos(θ))
                = 2 × U × sin(θ)
```

So:

```
U (zonal)      = -(V_east - V_west)  / (2 × sin(10°))
V (meridional) = -(V_north - V_south) / (2 × sin(10°))
W (vertical)   = V_zenith
```

The negative signs follow the radar convention where positive radial velocity = away from radar.

**Note**: `1 / (2 × sin(10°))` ≈ 2.88 — this **amplifies noise** in U and V by nearly 3×. This is why horizontal winds get noisy at high altitudes where off-zenith beams have low SNR.

**Output**: Four arrays of shape `(139,)`:
- `U`: Zonal wind (positive = eastward)
- `V`: Meridional wind (positive = northward)
- `W`: Vertical wind (positive = upward)
- `wind_speed`: Horizontal wind speed = √(U² + V²)

---

## Step 9: SNR Quality Filter — `apply_snr_filter()`

**Purpose**: Mask out unreliable wind estimates.

**What it does**:
For each altitude bin, check the SNR from **all 5 beams**. If any beam has SNR below the threshold (default: -10 dB), set U, V, W, and wind_speed to NaN at that altitude.

**Why all 5 beams?** The DBS formulas combine all beams — if even one beam has garbage data at a given height, the resulting wind is unreliable.

This is why the output typically has valid data from ~1.5 to ~18 km, with NaN above that (where the off-zenith beams lose signal).

---

## Step 10: Compute Physical Axes — `compute_axes()`

**Purpose**: Convert bin indices into physical units (m/s and km).

### Doppler Velocity Axis

```
wavelength = c / frequency = 3×10⁸ / 30×10⁶ = 10 m
t_sample   = ncoh × ipp = 256 × 160 µs = 40.96 ms
v_max      = wavelength / (4 × t_sample) = 10 / (4 × 0.04096) = 61.04 m/s
velocity   = linspace(-61.04, +61.04, 256)
```

### Height Axis

**Critical**: The range resolution depends on whether coded pulses are used.

```
if coded pulse (cflg=1):
    range_res = baud_length × c / 2 = 1 µs × 3×10⁸ / 2 = 150 m    ✓
else:
    range_res = pwd × c / 2 = 8 µs × 3×10⁸ / 2 = 1200 m           ✗ (wrong for this file!)
```

With `w1start = 10` (range window starts at bin 10):
```
height = (10 + [0, 1, 2, ..., 138]) × 150 m
       = [1500, 1650, 1800, ..., 22200] m
       = [1.50, 1.65, 1.80, ..., 22.20] km
```

**This is a common bug**: Using pulse width instead of baud length gives a height range of 12–180 km, which is physically wrong for a 30 MHz MST radar.

---

## Step 11: Output Generation

### Wind Profile Plots — `plot_wind_profiles()`

A 4-panel figure for each scan cycle:

```
┌──────────┬──────────┬──────────┬──────────┐
│  U (m/s) │  V (m/s) │  W (m/s) │ Speed    │
│          │          │          │ (m/s)    │
│ Height   │          │          │          │
│  (km)    │          │          │          │
│  ↑       │          │          │          │
│  │ →     │  →       │  →       │  →       │
└──────────┴──────────┴──────────┴──────────┘
```

Only plots non-NaN values (i.e., altitudes that passed the SNR filter).

### ASCII Data Files — `write_uvw_ascii()`

One file per scan cycle with a header block and columnar data:

```
*****HEADER*****
Scan cycle: 1
Range bins: 139
FFT points: 256
...
*****DATA*****
  Height             U             V             W
    1.50      -3.12500       1.87500       0.43750
    1.65      -2.87500       2.12500       0.31250
    ...
```

Only rows with all three valid (non-NaN) U, V, W values are written.

---

## Complete Data Flow Summary

```
.r4 file (47 MB, 165 blocks)
    │
    ▼ read_block_headers()
Block index: [{offset, beam, scan}, ...]  (165 entries)
    │
    ▼ read_radar_beam() × 5 beams
Complex I/Q: (4, 256, 139) per beam   ← 4 groups × 256 time samples × 139 heights
    │
    ▼ perform_fft()
Power spectrum: (256, 139) per beam    ← 256 Doppler bins × 139 heights
    │
    ▼ remove_dc_clutter()
Cleaned spectrum: (256, 139) per beam  ← center 3 bins interpolated
    │
    ▼ compute_spectral_moments()
Per beam: SNR(139), velocity(139), width(139)
    │
    ▼ compute_uvw() + apply_snr_filter()
U(139), V(139), W(139), speed(139)     ← NaN where SNR too low
    │
    ├──▶ plot_wind_profiles()  → wind_profiles_scanN.png
    └──▶ write_uvw_ascii()     → UVW_scanN.ascii
```

**Per scan cycle**: ~5.6 MB of raw data → 4 wind arrays of 139 values each.

**For the full file**: 8 complete scans → 8 sets of wind profiles, covering the same altitude range at different times during the observation period.

---

## What This Means for a Web App

The key data structures a frontend needs are:

1. **Header metadata** — radar parameters, number of scans (from `read_block_headers()`)
2. **Height axis** — 139 values in km (from `compute_axes()`)
3. **Velocity axis** — 256 values in m/s (from `compute_axes()`)
4. **Power spectra** — (256, 139) per beam per scan (from `perform_fft()` + `remove_dc_clutter()`)
5. **Spectral moments** — SNR, velocity, width per beam per scan (from `compute_spectral_moments()`)
6. **Wind profiles** — U, V, W, speed per scan (from `compute_uvw()`)

Processing takes a few seconds per scan cycle. For a responsive webapp, you'd want to **precompute all scans on file upload** and cache the results, rather than reprocessing on every user interaction.