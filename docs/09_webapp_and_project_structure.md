# Web Application & Project Structure

## Overview

The MST Radar Visualizer is a Dash web application that processes `.r4` binary radar data files and produces interactive wind profile visualizations. It replicates the functionality of a reference PythonAnywhere-hosted app (see `reference/` screenshots) with improved UI/UX and interactive Plotly plots.

---

## Web App Architecture

### App Factory Pattern

The app uses a factory pattern (`mst_radar/app/__init__.py`) to avoid circular imports:

```python
from mst_radar.app import create_app
app = create_app()
app.run(debug=True, port=8050)
```

`create_app()` assembles the layout, registers callbacks, and returns a configured Dash app.

### Module Responsibilities

```
mst_radar/app/
├── __init__.py      create_app() factory
├── config.py        COLORS dict, PLOT_TEMPLATE, UPLOAD_DIR, SAMPLE_FILE path
├── layout.py        All UI components (sidebar, upload card, params, controls, main panel, CSS)
├── callbacks.py     File upload/validation, scan/beam switching, plot updates, cache management
└── figures.py       build_beam_figure(), build_uvw_figure(), build_empty_figure()
```

### Data Flow

```
User uploads .r4 file (or clicks "Load Sample File")
    │
    ▼ callbacks.py: on_file_load()
    ├── Size check (< 200 MB)
    ├── Write to temp dir
    ├── validate_r4_file() → extension, header sanity, block alignment
    ├── process_file() → precompute ALL scans
    │   ├── read_block_headers() → block index
    │   ├── For each complete scan (1-8):
    │   │   ├── read_radar_beam() × 5 beams
    │   │   ├── perform_fft() + remove_dc_clutter()
    │   │   ├── compute_spectral_moments()
    │   │   ├── compute_uvw() + apply_snr_filter()
    │   │   └── Store in results dict
    │   └── Cache results in memory
    └── Build UI: status, params table, scan buttons
    │
    ▼ callbacks.py: update_plot()
    ├── Triggered by: scan button click, beam radio change, or new file load
    ├── Reads from CACHE (instant, no reprocessing)
    └── Calls build_uvw_figure() or build_beam_figure()
```

### Views

**UVW Winds** (default): 4-panel plot showing U (Zonal), V (Meridional), W (Vertical), Wind Speed vs Height.

**Per-Beam** (East/West/Zenith/North/South): 4-panel plot showing Doppler Frequency (Hz), Doppler Velocity (m/s), Doppler Spread (m/s), SNR (dB) vs Height.

### Caching Strategy

All scan cycles are processed on upload and stored in an in-memory dict (`CACHE`). Switching scans or beam views triggers only a figure rebuild (milliseconds), not reprocessing (seconds). This is a single-user design — suitable for local use and demo, not multi-tenant deployment.

---

## File Validation

`mst_radar/validation.py` provides `validate_r4_file(filepath, filename)` which checks:

| Check | What it verifies | Error example |
|-------|-----------------|---------------|
| Extension | Filename ends with `.r4` (case-insensitive) | "Expected .r4 file, got '.txt'" |
| File exists | Path is a readable file | "File not found" |
| Minimum size | At least 128 bytes for one header | "File too small (64 bytes)" |
| Radar type | Bytes 0-1 are 1 (30 MHz) or 2 (53 MHz) | "Invalid radar type 8227" |
| Range bins | `nrgb` > 0 and < 10000 | "Invalid number of range bins: -1" |
| FFT size | `nfft` is a power of 2 | "Invalid FFT size 300" |
| Incoherent int. | `nicoh` > 0 | "Invalid number of incoherent integrations: 0" |
| Beam count | `nbeams` = 5 (DBS mode) | "Expected 5 beams, got 3" |
| Block alignment | File size is exact multiple of block size | "286 bytes leftover" |

Validation runs before any processing. Invalid uploads are deleted from the temp directory.

---

## Project Structure

### Package Layout

```
main_2/
├── run.py                      Entry point for the web app
├── requirements.txt            dash, dash-bootstrap-components, plotly, numpy, matplotlib
├── .gitignore                  Python artifacts, data files, generated outputs
│
├── mst_radar/                  Main Python package
│   ├── __init__.py             __version__ = "1.0.0"
│   ├── constants.py            C, RADAR_FREQ, BEAM_IDS, BEAM_ORDER, BEAM_ID_TO_NAME
│   ├── processing.py           All signal processing (280 lines, 11 functions)
│   ├── validation.py           validate_r4_file() (79 lines)
│   └── app/                    Dash web application
│       ├── __init__.py         create_app() factory (21 lines)
│       ├── config.py           COLORS, PLOT_TEMPLATE, UPLOAD_DIR, SAMPLE_FILE (58 lines)
│       ├── layout.py           UI components and custom CSS (235 lines)
│       ├── callbacks.py        All Dash callbacks (258 lines)
│       └── figures.py          Plotly figure builders (138 lines)
│
├── process_radar_data.py       CLI script — re-exports from package, adds matplotlib plots + ASCII output
├── 3AU2022SHT1.r4              Sample data file (45 MB)
└── reference/                  Reference app screenshots (6 PNGs)
```

### Design Decisions

**Why a package (`mst_radar/`) instead of a single file?**
- Separation of concerns: processing logic is independent of the web framework
- The processing module can be imported by other tools (CLI, notebooks, future APIs)
- Validation is isolated and testable
- Web app components (layout, callbacks, figures) each have clear responsibilities

**Why re-export from `process_radar_data.py`?**
- Backward compatibility: any existing code that does `from process_radar_data import parse_header` still works
- The CLI script retains matplotlib plotting and ASCII output that the web app doesn't need

**Why in-memory cache, not a database?**
- This is a single-user tool for a B.E. project
- Processing takes ~15 seconds for all 8 scans — worth doing once on upload
- A full 8-scan result set is ~50 MB of numpy arrays — fits easily in memory

---

## Comparison with Reference App

The reference app (screenshots in `reference/`) is a PythonAnywhere-hosted web app processing the same `.r4` file. Our app matches its functionality:

| Feature | Reference App | Our App |
|---------|--------------|---------|
| File upload | Drag & drop | Drag & drop + "Load Sample File" button |
| System parameters | Table display | Key-value display from header |
| Scan selector | Numbered buttons | Numbered buttons (1-8) |
| Beam selector | Radio buttons (UVW + 5 beams) | Radio buttons (UVW + 5 beams) |
| Per-beam plots | Doppler Freq, Velocity, Spread, SNR | Same 4 panels |
| UVW plots | U, V, W, + combined | U, V, W, Wind Speed |
| Plot interactivity | Static | Interactive (Plotly zoom, pan, hover) |
| File validation | None visible | Extension + header + block alignment |
| UI theme | Light/plain | Dark theme with Inter font |

### Output Validation

The wind profiles from both apps match in shape and magnitude (compared at Scan 1):
- **Velocity profiles**: Same features at same altitudes (e.g., East beam negative excursion at 8-12 km)
- **SNR profiles**: Same peak at low altitudes, same rolloff pattern
- **UVW winds**: U, V in same ±5-10 m/s range, W near zero, noise above 18 km
- **Height range**: Both cover 1.5-22 km

Minor differences are display choices (signed vs absolute Doppler frequency) rather than processing errors.

---

## Deployment

### Local Development

```bash
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

### Production (Basic)

```bash
# Use production host and disable debug
DEBUG=0 HOST=0.0.0.0 PORT=8050 python run.py
```

### With Gunicorn (Recommended for Production)

```bash
pip install gunicorn
gunicorn "mst_radar.app:create_app()" -b 0.0.0.0:8050 -w 1
```

Note: Use only 1 worker (`-w 1`) since the app uses an in-memory cache that is not shared across processes.

---

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `dash` | ≥2.14.0 | Web framework |
| `dash-bootstrap-components` | ≥1.5.0 | Bootstrap-styled components |
| `plotly` | ≥5.18.0 | Interactive plots |
| `numpy` | ≥1.24.0 | Array operations, FFT |
| `matplotlib` | ≥3.7.0 | Static plots (CLI script only) |

Runtime dependencies are `dash`, `plotly`, `numpy` (~50 MB installed). `matplotlib` is only needed for the CLI script.
