# Implementation Details

## Code Structure

All processing code lives in a single file: `process_radar_data.py` (583 lines). The file is organized into logical sections:

```
Lines   1-3:    Imports (numpy, struct, matplotlib)
Lines   5-11:   Constants (C, RADAR_FREQ, BEAM_IDS, BEAM_ORDER)
Lines  14-54:   parse_header()
Lines  57-92:   read_block_headers()
Lines  95-137:  read_radar_beam()
Lines 140-160:  perform_fft()
Lines 163-181:  remove_dc_clutter()
Lines 184-212:  estimate_noise_hildebrand_sekhon()
Lines 215-280:  compute_spectral_moments()
Lines 283-317:  compute_axes()
Lines 320-344:  compute_uvw()
Lines 347-362:  apply_snr_filter()
Lines 365-406:  process_scan_cycle()
Lines 409-456:  plot_wind_profiles(), plot_power_spectrum()
Lines 459-483:  write_uvw_ascii()
Lines 486-583:  Main script (__main__ block)
```

---

## Function-by-Function Documentation

### `parse_header(filename, offset=0)`

**Purpose:** Read and decode a 128-byte WT-MCRSP-3.0 header at any file offset.

**Changes from original:**
- Added `offset` parameter (was always 0)
- Added `baud_length` (bytes 2-4) — critical for coded pulse range resolution
- Added `cflg` (bytes 16-18) — coded pulse flag
- Added `beam` (bytes 42-44) — beam position ID (varies per block)
- Added `scan_cycle` (bytes 44-46) — scan cycle number (varies per block)

**Returns:** Dict with 13 fields.

---

### `read_block_headers(filename)` — NEW

**Purpose:** Scan the entire `.r4` file and parse the header at every block boundary.

**Algorithm:**
1. Read the first header to get dimensions (nfft, nrgb)
2. Compute block_size = 128 + nfft * nrgb * 8
3. Compute n_blocks = file_size // block_size
4. For each block, parse header at offset `i * block_size`
5. Map beam_id → beam_name using `BEAM_ID_TO_NAME`

**Returns:** Tuple of (blocks_list, base_header, block_size)

**Performance note:** Parsing 165 headers takes ~10ms. Each header read opens/closes the file (via `parse_header()`). For very large files, this could be optimized with a single file handle, but for 45 MB files it's negligible.

---

### `read_radar_beam(filename, beam_direction='zenith', scan_cycle=1)` — REWRITTEN

**Purpose:** Read the I/Q data for one beam direction from one scan cycle.

**Changes from original:**
- Takes `beam_direction` (string) instead of `beam_index` (integer)
- Takes `scan_cycle` parameter
- Uses `read_block_headers()` to find the correct blocks
- Seeks to each block's data offset independently (skipping interleaved headers)
- Reads I/Q data in block layout: `[I[0..139], Q[0..139]]` per frame

**Data reading detail:**
```python
raw = f.read(nfft * nrgb * 8)                    # 286,720 bytes
samples = np.frombuffer(raw, dtype=np.int32)      # 71,680 int32 values
samples = samples.reshape(nfft, 2 * nrgb)         # (256, 280)
i_data = samples[:, :nrgb].astype(np.float64)     # (256, 140) I values
q_data = samples[:, nrgb:].astype(np.float64)     # (256, 140) Q values
beam_data[group_idx] = i_data + 1j * q_data       # Complex combination
```

**Returns:** Tuple of (beam_data `(4, 256, 140)` complex128, header dict)

---

### `perform_fft(beam_data, header)` — FIXED

**Purpose:** Compute the incoherently-averaged Doppler power spectrum.

**Changes from original:**
- FFTs each nicoh group independently instead of averaging I/Q first
- Accumulates power (|FFT|^2) across groups
- Returns LINEAR power (not dB) — required for Hildebrand-Sekhon to work correctly

**Key distinction:** The old code returned `power_db` (log scale). The new code returns `power` (linear scale). Log conversion happens only for plotting, not for moment computation.

---

### `remove_dc_clutter(spectrum, n_bins=3)` — NEW

**Purpose:** Remove ground clutter from zero-Doppler bins.

**Algorithm:** Replace the central `n_bins` of each range bin's spectrum with the average of the first non-replaced neighbors on either side.

**Operates in-place** on the spectrum array and also returns it for convenience.

---

### `estimate_noise_hildebrand_sekhon(spectrum_1d, navg)` — NEW

**Purpose:** Estimate the noise floor for a single range bin's power spectrum.

**Input:** 1D array of `nfft=256` power values (linear scale), and `navg=nicoh=4`.

**Output:** Scalar noise level.

**Implementation detail:** Uses a single-pass algorithm with running sums for O(N) complexity. The sorted-then-scan approach avoids needing to recompute statistics at each step.

---

### `compute_spectral_moments(spectrum, velocity_axis, navg)` — NEW

**Purpose:** Compute SNR, radial velocity, and spectral width for all range bins.

**Algorithm per range bin:**
1. Call `estimate_noise_hildebrand_sekhon()` → noise level
2. Subtract noise: `signal = max(P - noise, 0)`
3. Find peak, expand to find contiguous signal region
4. Compute M0, M1, M2 over signal region
5. Compute SNR from M0

**Returns:** Dict with 4 arrays of shape `(nrgb=140,)`: `snr_db`, `radial_velocity`, `spectral_width`, `noise_level`.

**Edge case handling:** If peak signal is <= 0 after noise subtraction (entire spectrum is noise), the bin gets NaN for all outputs.

---

### `compute_axes(header)` — FIXED

**Purpose:** Compute the Doppler velocity axis and height (range) axis.

**Critical fix:** When `cflg == 1` (coded pulse), range resolution uses `baud_length` instead of `pwd`:

```python
if header['cflg'] == 1 and header['baud_length'] > 0:
    range_res = (header['baud_length'] * 1e-6 * C) / 2   # 150 m
else:
    range_res = (header['pwd'] * 1e-6 * C) / 2            # 1200 m (fallback)
```

**Velocity axis:** `np.linspace(-v_max, v_max, nfft, endpoint=False)` — centered at 0 after fftshift.

---

### `compute_uvw(beam_moments, theta_deg=10.0)` — NEW

**Purpose:** Apply DBS formulas to convert 5 radial velocities into U, V, W.

**Sign convention:** Negative sign on U and V per NARL spec:
```python
U = -(V_east - V_west) / (2 * sin(theta))
V = -(V_north - V_south) / (2 * sin(theta))
W = V_zenith
```

**Input:** Dict mapping beam names to their spectral moments dicts (each containing `radial_velocity` array).

---

### `apply_snr_filter(winds, beam_moments, threshold_db=-10.0)` — NEW

**Purpose:** Set wind values to NaN where any beam's SNR is below threshold.

**Logic:** ALL 5 beams must have SNR >= threshold for a bin to be kept. This is conservative — a single noisy beam direction invalidates the wind estimate at that altitude.

---

### `process_scan_cycle(filename, scan_cycle=1, ...)` — NEW

**Purpose:** Orchestrate the full L2 pipeline for one scan cycle.

**Flow:**
1. Parse header and compute axes
2. Loop over 5 beam directions:
   - `read_radar_beam()` → I/Q data
   - `perform_fft()` → power spectrum
   - `remove_dc_clutter()` → cleaned spectrum
   - `compute_spectral_moments()` → radial velocities + SNR
3. `compute_uvw()` → U, V, W, wind_speed
4. `apply_snr_filter()` → quality control

---

### Output Functions — NEW

**`plot_wind_profiles()`**: 4-panel figure (U, V, W, wind_speed) sharing a y-axis (height). Valid data plotted as line+markers, NaN gaps automatically skipped.

**`plot_power_spectrum()`**: Doppler spectra at 5 representative heights. Extracted from the original script's plotting code.

**`write_uvw_ascii()`**: Writes Header + Data sections matching the reference format from `02082024_170514UVW3.ascii`.

---

## Data Flow and Array Shapes

| Stage | Array | Shape | Type |
|-------|-------|-------|------|
| Raw read | beam_data | (4, 256, 140) | complex128 |
| FFT output | power | (256, 140) | float64 (linear) |
| After DC removal | power | (256, 140) | float64 (linear) |
| Spectral moments | radial_velocity | (140,) | float64 |
| Spectral moments | snr_db | (140,) | float64 |
| Wind components | U, V, W | (140,) | float64 |
| Height axis | height_km | (140,) | float64 |
| Velocity axis | velocity | (256,) | float64 |

---

## Performance

For `3AU2022SHT1.r4` (47 MB, 8 complete scan cycles):

- File scanning (165 block headers): ~10 ms
- Processing one scan cycle (5 beams): ~2 seconds
  - Reading 20 blocks: ~0.5 s
  - FFT + power computation: ~0.3 s
  - DC removal: ~0.01 s
  - Spectral moments (140 bins x 5 beams): ~1 s
  - UVW computation: negligible
- Total for 8 scan cycles: ~16 seconds
- Plot generation: ~1 s per plot
