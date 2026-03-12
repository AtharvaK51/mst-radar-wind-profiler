# Project Overview: MST Radar L2 Wind Retrieval

## What Is This Project?

This project processes raw binary radar data (`.r4` files) from a 30 MHz MST (Mesosphere-Stratosphere-Troposphere) radar and produces **Level-2 (L2) wind profiles**: the three-dimensional atmospheric wind vector (U, V, W) at each altitude gate.

- **U** = Zonal wind (East-West component, positive = eastward)
- **V** = Meridional wind (North-South component, positive = northward)
- **W** = Vertical wind (positive = upward)

The radar is located at the **National Atmospheric Research Laboratory (NARL)**, Gadanki, India (13.5N, 79.2E). The data file `3AU2022SHT1.r4` was recorded on **August 3, 2022** using the 30 MHz radar system in Doppler Beam Swinging (DBS) mode.

## Context Within the BE Project

This codebase is part of the Bachelor of Engineering (B.E.) final-year project titled **"Python Visualizer for MST Radar"** by Atharva Kothawade and Sarvesh Rajoba at Pune Institute of Computer Technology, under the guidance of Dr. Y. Ravinder.

### Project Repository Structure

```
/home/atharva/Documents/BE-Project/
├── main/main_2/                        ← ACTIVE CODEBASE (this directory)
│   ├── process_radar_data.py           ← Main processing script (583 lines)
│   ├── 3AU2022SHT1.r4                  ← Binary radar data (45 MB)
│   ├── CLAUDE.md                       ← Project instructions
│   ├── docs/                           ← This documentation
│   ├── r4_header_analysis.md           ← Header format analysis
│   └── wt_mcrsp_data_header_analysis.md← WT-MCRSP-3.0 spec
├── UVW_plots/                          ← Reference L2 outputs
│   ├── MST_Radar_Plotter_SPEC.md       ← DBS formulas & beam naming
│   ├── 02082024_170514UVW3.ascii       ← Reference UVW ASCII output
│   └── MST_Radar_Visualizer.ipynb      ← Reference visualization notebook
├── main/                               ← Legacy readers
├── task-1/                             ← FFT validation demos
└── Research Paper/
    ├── 85_22_Estimation.pdf            ← Sudharani 2015 (key algorithms)
    ├── conference_101719.tex           ← IEEE survey paper (our work)
    ├── springer/springer_survey_paper.tex ← Springer survey paper (our work)
    └── report.txt                      ← Stage I project report (our work)
```

## What the Code Produces

Running `python process_radar_data.py` generates:

| Output | Description |
|--------|-------------|
| `power_spectrum.png` | Doppler power spectrum for the zenith beam (scan 1) |
| `wind_profiles_scan1.png` ... `wind_profiles_scan8.png` | 4-panel wind plots (U, V, W, speed) per scan cycle |
| `UVW_scan1.ascii` ... `UVW_scan8.ascii` | ASCII wind data files matching the reference format |
| Console output | File structure analysis, radar parameters, derived physics, wind statistics |

## Architecture: The Processing Pipeline

```
                           ┌─────────────────────┐
                           │  Binary .r4 File     │
                           │  (47.3 MB, 165 blocks)│
                           └─────────┬───────────┘
                                     │
                           ┌─────────▼───────────┐
                           │  read_block_headers()│  Scan all 165 blocks
                           │  parse_header()      │  Extract beam IDs, scan cycles
                           └─────────┬───────────┘
                                     │
                    ┌────────────────┼────────────────┐
                    │                │                │
              ┌─────▼─────┐  ┌──────▼──────┐  ┌─────▼─────┐
              │  East Beam │  │ Zenith Beam │  │ West Beam │  ... (5 beams)
              │  read_     │  │ read_       │  │ read_     │
              │  radar_    │  │ radar_      │  │ radar_    │
              │  beam()    │  │ beam()      │  │ beam()    │
              └─────┬──────┘  └──────┬──────┘  └─────┬─────┘
                    │                │                │
              ┌─────▼──────┐  ┌──────▼──────┐  ┌─────▼─────┐
              │ perform_   │  │ perform_    │  │ perform_  │
              │ fft()      │  │ fft()       │  │ fft()     │  Incoherent
              │ (power     │  │ (power      │  │ (power    │  Averaging
              │  domain)   │  │  domain)    │  │  domain)  │
              └─────┬──────┘  └──────┬──────┘  └─────┬─────┘
                    │                │                │
              ┌─────▼──────┐  ┌──────▼──────┐  ┌─────▼─────┐
              │ remove_dc_ │  │ remove_dc_  │  │ remove_dc_│
              │ clutter()  │  │ clutter()   │  │ clutter() │
              └─────┬──────┘  └──────┬──────┘  └─────┬─────┘
                    │                │                │
              ┌─────▼──────┐  ┌──────▼──────┐  ┌─────▼─────┐
              │ compute_   │  │ compute_    │  │ compute_  │
              │ spectral_  │  │ spectral_   │  │ spectral_ │  Hildebrand-
              │ moments()  │  │ moments()   │  │ moments() │  Sekhon +
              │ → Vr_east  │  │ → Vr_zenith │  │ → Vr_west │  Moments
              └─────┬──────┘  └──────┬──────┘  └─────┬─────┘
                    │                │                │
                    └────────────────┼────────────────┘
                                     │
                           ┌─────────▼───────────┐
                           │   compute_uvw()      │  DBS Formula
                           │   U = -(Ve-Vw)/2sinθ │
                           │   V = -(Vn-Vs)/2sinθ │
                           │   W = Vz              │
                           └─────────┬───────────┘
                                     │
                           ┌─────────▼───────────┐
                           │  apply_snr_filter()  │  Quality Control
                           └─────────┬───────────┘
                                     │
                    ┌────────────────┼────────────────┐
                    │                │                │
              ┌─────▼─────┐  ┌──────▼──────┐  ┌─────▼─────┐
              │ plot_wind_ │  │ write_uvw_  │  │ Console   │
              │ profiles() │  │ ascii()     │  │ Output    │
              └────────────┘  └─────────────┘  └───────────┘
```

## Key Numbers for 3AU2022SHT1.r4

| Parameter | Value |
|-----------|-------|
| Radar frequency | 30 MHz |
| Wavelength | 10 m |
| File size | 47,329,920 bytes |
| Total blocks | 165 |
| Block size | 286,848 bytes (128 header + 286,720 data) |
| Scan cycles | 8 complete + 1 partial |
| Beams per cycle | 5 (East, West, Zenith, North, South) |
| Range bins | 140 |
| FFT points | 256 |
| Height coverage | 1.5 - 22.35 km |
| Range resolution | 150 m |
| Max Doppler velocity | +/- 61.04 m/s |
| DBS zenith angle | 10 degrees |
