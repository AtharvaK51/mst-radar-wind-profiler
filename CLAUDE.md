# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MST (Mesosphere-Stratosphere-Troposphere) Radar Data Processing and Visualization project. Processes binary `.r4` radar data files from the 30MHz MST radar at **NARL, Gadanki, India** (13.5°N, 79.2°E). Uses 5-beam Doppler Beam Swinging (DBS) for 3D atmospheric wind profiling. Implements full L2 wind retrieval: U (zonal), V (meridional), W (vertical) at each altitude.

Includes a **Dash web application** for interactive visualization and a **CLI script** for batch processing.

Part of the B.E. final-year project **"Python Visualizer for MST Radar"** by Atharva Kothawade and Sarvesh Rajoba (PICT), guided by Dr. Y. Ravinder.

## Development Commands

```bash
# Activate virtual environment
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the web app
python run.py
# → http://127.0.0.1:8050/

# Run the CLI processing script (static plots + ASCII files)
python process_radar_data.py

# Environment variables for run.py
DEBUG=1 HOST=127.0.0.1 PORT=8050 python run.py
```

## Repository Structure

```
main_2/
├── run.py                              ← Web app entry point
├── requirements.txt                    ← Python dependencies
├── mst_radar/                          ← Main package (1,076 lines)
│   ├── __init__.py                     ← Package version (1.0.0)
│   ├── constants.py                    ← Beam IDs, radar frequencies, speed of light
│   ├── processing.py                   ← Signal processing functions (280 lines)
│   ├── validation.py                   ← .r4 file validation (79 lines)
│   └── app/                            ← Dash web application (710 lines)
│       ├── __init__.py                 ← App factory (create_app)
│       ├── config.py                   ← Colors, plot template, upload settings
│       ├── layout.py                   ← Sidebar, main panel, custom CSS
│       ├── callbacks.py                ← Upload, validation, plot updates
│       └── figures.py                  ← Plotly figure builders
├── process_radar_data.py               ← CLI script with matplotlib (182 lines)
├── 3AU2022SHT1.r4                      ← Sample binary radar data (45 MB, Aug 3 2022)
├── CLAUDE.md                           ← This file
├── r4_header_analysis.md               ← Sample file header analysis
├── wt_mcrsp_data_header_analysis.md    ← WT-MCRSP-3.0 header spec
├── reference/                          ← Reference app screenshots for comparison
└── docs/                               ← Detailed documentation (9 files)
    ├── 01_project_overview.md
    ├── 02_binary_format_discovery.md
    ├── 03_signal_processing_algorithms.md
    ├── 04_implementation_details.md
    ├── 05_research_papers_knowledge.md
    ├── 06_results_and_validation.md
    ├── 07_physics_reference.md
    ├── 08_r4_processing_walkthrough.md
    └── 09_webapp_and_project_structure.md
```

## Architecture

### Web App (`mst_radar/app/`)

Dash + Plotly application with dark-themed UI:
- **File upload** with drag-and-drop + "Load Sample File" button
- **`.r4` validation** — checks extension, header sanity, block alignment before processing
- **System parameters** table populated from file header
- **Scan cycle selector** (buttons 1–8) and **beam view** radio (UVW, East, West, Zenith, North, South)
- **Interactive Plotly plots** — per-beam: Doppler Frequency (Hz), Velocity, Spread, SNR; UVW: U, V, W, Wind Speed
- All scans precomputed on upload, cached in memory for instant switching

### Processing Pipeline (`mst_radar/processing.py`)

```
Binary .r4 file
    → read_block_headers()          # scan all 165 blocks, build index
    → read_radar_beam() × 5        # per beam direction, block-aware reading
    → perform_fft()                 # FFT + incoherent averaging (power domain)
    → remove_dc_clutter()           # interpolate zero-Doppler bins
    → compute_spectral_moments()    # Hildebrand-Sekhon noise + M0/M1/M2
    → compute_uvw()                 # DBS: U, V, W from 5 radial velocities
    → apply_snr_filter()            # mask low-SNR bins
```

### Key Functions in `mst_radar/processing.py`

| Function | Purpose |
|----------|---------|
| `parse_header(filename, offset)` | Read 128-byte binary header at any offset |
| `read_block_headers(filename)` | Scan entire file, parse all interleaved block headers |
| `read_radar_beam(filename, beam_direction, scan_cycle)` | Block-aware reader for one beam's nicoh groups |
| `perform_fft(beam_data, header)` | FFT per nicoh group, \|FFT\|², incoherent average |
| `remove_dc_clutter(spectrum, n_bins)` | Interpolate zero-Doppler bins |
| `estimate_noise_hildebrand_sekhon(spectrum_1d, navg)` | Per-range-bin noise floor (sort-then-scan, R>1) |
| `compute_spectral_moments(spectrum, velocity_axis, navg)` | SNR (dB), radial velocity (M1), spectral width (M2) |
| `compute_axes(header)` | Doppler velocity & height axes (coded pulse aware) |
| `compute_uvw(beam_moments, theta_deg)` | DBS wind formulas for U, V, W |
| `apply_snr_filter(winds, beam_moments, threshold_db)` | Mask low-SNR bins across all 5 beams |
| `process_scan_cycle(filename, scan_cycle, ...)` | Full L2 retrieval orchestrator for one scan |

### Validation (`mst_radar/validation.py`)

`validate_r4_file(filepath, filename)` checks:
1. File extension is `.r4`
2. File exists and is large enough
3. Header sanity: `radar_type` ∈ {1, 2}, `nfft` is power of 2, `nbeams` = 5, `nrgb`/`nicoh` > 0
4. File size is exact multiple of block size (no partial blocks)

### Binary Data Format (.r4 files)

**IMPORTANT**: Interleaved 128-byte headers before EVERY data block, not just one at the start.

**Block structure**: `block_size = 128 + nfft × nrgb × 8 = 286,848 bytes`

**File organization** (3AU2022SHT1.r4 = 47,329,920 bytes = 165 blocks):
- 20 blocks per scan cycle (5 beams × 4 nicoh groups)
- 8 complete scan cycles + 1 partial (scan 9 has only 5 blocks)
- Beam order: East(6842), West(7022), Zenith(1), North(6932), South(7112)

**Header fields** (128 bytes, little-endian `<h`):
- Bytes 0-1: `radar_type` (1=30MHz, 2=53MHz)
- Bytes 2-3: `baud_length` (µs, coded pulse resolution)
- Bytes 4-5: `nrgb` (=139), Bytes 6-7: `nfft` (=256)
- Bytes 8-9: `ncoh` (=256), Bytes 10-11: `nicoh` (=4)
- Bytes 12-13: `ipp` (=160 µs), Bytes 14-15: `pwd` (=8 µs)
- Bytes 16-17: `cflg` (=1 coded), Bytes 20-21: `w1start` (=10)
- Bytes 40-41: `nbeams` (=5), Bytes 42-43: `beam` (varies), Bytes 44-45: `scan_cycle`

### 5-Beam DBS Configuration (θ = 10° off-zenith)

- East (6842) + West (7022) → zonal wind U
- North (6932) + South (7112) → meridional wind V
- Zenith (1) → vertical wind W

**DBS Formulas**: `U = -(Ve-Vw)/(2sinθ)`, `V = -(Vn-Vs)/(2sinθ)`, `W = Vz`

## Physics Reference (for 3AU2022SHT1.r4)

```
Wavelength:          10 m (30 MHz)
Range resolution:    150 m (coded pulse, baud=1µs, NOT pwd=8µs)
Height coverage:     1.5 - 22.35 km (139 bins × 150m, offset by w1start=10)
Effective PRF:       24.41 Hz (PRF/ncoh = 6250/256)
Nyquist velocity:    ±61.04 m/s
DBS zenith angle:    10°
Radar location:      NARL, Gadanki (13.5°N, 79.2°E)
```

## Key Algorithms

- **Incoherent Averaging**: FFT each nicoh group independently, compute |FFT|², average power spectra (NOT complex averaging)
- **DC Clutter Removal**: Linear interpolation over 3 central zero-Doppler bins
- **Noise Estimation**: Hildebrand-Sekhon (sort ascending, accumulate until R = mean²/(variance × navg) > 1)
- **Spectral Moments**: M0 (signal power/SNR), M1 (mean Doppler velocity), M2 (spectral width) from contiguous signal region around peak
- **SNR Filtering**: Mask wind values where any of the 5 beams has SNR below threshold (-10 dB default)

## Current Limitations

- No formal test framework
- High-altitude (>18 km) winds can be noisy due to low off-zenith beam SNR (1/(2sin10°) ≈ 2.88× noise amplification)
- Single-user web app (in-memory cache, no database)

## Documentation

### Header Format Specs
- `wt_mcrsp_data_header_analysis.md`: Complete WT-MCRSP-3.0 header format specification
- `r4_header_analysis.md`: Sample file header analysis

### Detailed Processing Documentation (`docs/`)
- `01_project_overview.md`: Project context, repository structure, architecture
- `02_binary_format_discovery.md`: .r4 format reverse-engineering, interleaved headers, beam IDs
- `03_signal_processing_algorithms.md`: Full algorithm details with equations (FFT, Hildebrand-Sekhon, DBS)
- `04_implementation_details.md`: Function-by-function code documentation, array shapes
- `05_research_papers_knowledge.md`: Knowledge extracted from 6 research sources
- `06_results_and_validation.md`: Output verification, wind statistics for all 8 scans
- `07_physics_reference.md`: Radar physics fundamentals, Bragg scattering, atmospheric context
- `08_r4_processing_walkthrough.md`: End-to-end data flow walkthrough
- `09_webapp_and_project_structure.md`: Web app architecture, project restructuring, validation
