# MST Radar Wind Profiler

A Python web application for processing and visualizing MST (Mesosphere-Stratosphere-Troposphere) radar data. Reads binary `.r4` files from the **30 MHz MST radar at NARL, Gadanki, India** and produces Level-2 atmospheric wind profiles (U, V, W) using Doppler Beam Swinging (DBS).

Built as a B.E. final-year project — **"Python Visualizer for MST Radar"** — at Pune Institute of Computer Technology.

**Authors:** Atharva Kothawade & Sarvesh Rajoba
**Guide:** Dr. Y. Ravinder

---

## Features

- **Interactive web dashboard** — Dash + Plotly with a dark-themed UI
- **Drag-and-drop upload** for `.r4` binary radar files with format validation
- **Per-beam Doppler profiles** — Frequency, Velocity, Spread, SNR vs Height
- **UVW wind profiles** — Zonal (U), Meridional (V), Vertical (W), Wind Speed
- **Scan cycle switching** — browse through all observation periods in the file
- **Full L2 wind retrieval pipeline** — FFT, incoherent averaging, Hildebrand-Sekhon noise estimation, spectral moments, DBS wind computation
- **CLI batch processing** with matplotlib plots and ASCII output

## How It Works

```
.r4 binary file
  → Read interleaved block headers (128 bytes each)
  → Extract I/Q data for 5 beam directions
  → FFT + incoherent averaging → Doppler power spectra
  → DC clutter removal (interpolation)
  → Hildebrand-Sekhon noise estimation
  → Spectral moments (SNR, velocity, width)
  → DBS wind retrieval: U, V, W from 5 radial velocities
  → SNR quality filtering
  → Interactive plots / ASCII output
```

## Quick Start

### Prerequisites

- Python 3.10+
- A `.r4` radar data file (sample file included via "Load Sample File" button)

### Setup

```bash
# Clone the repository
git clone https://github.com/AtharvaK51/mst-radar-wind-profiler.git
cd mst-radar-wind-profiler

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate    # Linux/macOS
# .venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt
```

### Run the Web App

```bash
python run.py
```

Open http://127.0.0.1:8050 in your browser. Upload a `.r4` file or click **Load Sample File** to get started.

### Run the CLI Script

```bash
python process_radar_data.py
```

Generates `wind_profiles_scanN.png`, `power_spectrum.png`, and `UVW_scanN.ascii` for all scan cycles.

## Project Structure

```
├── run.py                    ← Web app entry point
├── requirements.txt          ← Python dependencies
├── mst_radar/                ← Main package
│   ├── constants.py          ← Beam IDs, radar frequencies
│   ├── processing.py         ← Signal processing (FFT, noise, moments, DBS)
│   ├── validation.py         ← .r4 file format validation
│   └── app/                  ← Dash web application
│       ├── __init__.py       ← App factory
│       ├── config.py         ← Theme colors, plot template
│       ├── layout.py         ← UI components, CSS
│       ├── callbacks.py      ← Upload, validation, plot updates
│       └── figures.py        ← Plotly figure builders
├── process_radar_data.py     ← CLI script (matplotlib + ASCII)
└── docs/                     ← Detailed documentation (9 files)
```

## Radar Parameters (30 MHz MST Radar)

| Parameter | Value |
|-----------|-------|
| Frequency | 30 MHz (wavelength = 10 m) |
| Range resolution | 150 m (coded pulse) |
| Height coverage | 1.5 – 22.35 km |
| Nyquist velocity | ±61.04 m/s |
| Beam configuration | 5-beam DBS (E, W, Z, N, S at θ=10°) |
| Location | NARL, Gadanki (13.5°N, 79.2°E) |

## Tech Stack

- **Backend/Processing:** Python, NumPy
- **Web Framework:** Dash 4.x
- **Plotting:** Plotly
- **UI Components:** Dash Bootstrap Components (Slate theme)
- **CLI Plots:** Matplotlib

## Documentation

Detailed documentation is in the `docs/` directory:

- [Project Overview](docs/01_project_overview.md)
- [Binary Format Discovery](docs/02_binary_format_discovery.md)
- [Signal Processing Algorithms](docs/03_signal_processing_algorithms.md)
- [Implementation Details](docs/04_implementation_details.md)
- [Research Papers Knowledge](docs/05_research_papers_knowledge.md)
- [Results and Validation](docs/06_results_and_validation.md)
- [Physics Reference](docs/07_physics_reference.md)
- [Processing Walkthrough](docs/08_r4_processing_walkthrough.md)
- [Web App & Project Structure](docs/09_webapp_and_project_structure.md)

## License

This project is part of academic coursework at PICT, Pune.
