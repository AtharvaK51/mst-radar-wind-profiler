import os
import json
import base64

import dash
from dash import Input, Output, State, html, no_update

from mst_radar.constants import BEAM_ORDER, BEAM_IDS, RADAR_FREQ
from mst_radar.processing import (
    read_block_headers, read_radar_beam, perform_fft,
    remove_dc_clutter, compute_spectral_moments, compute_axes, compute_uvw,
    apply_snr_filter,
)
from mst_radar.validation import validate_r4_file
from mst_radar.app.config import COLORS, UPLOAD_DIR, SAMPLE_FILE, MAX_UPLOAD_SIZE_MB
from mst_radar.app.figures import build_beam_figure, build_uvw_figure, build_empty_figure


# ── Processing helper ────────────────────────────────────────────────────────

def process_file(filepath):
    """Process entire .r4 file and return all results."""
    blocks, header, block_size = read_block_headers(filepath)
    velocity, height_km, physics = compute_axes(header)

    scan_cycles = sorted(set(b["scan_cycle"] for b in blocks))
    complete_scans = []
    for sc in scan_cycles:
        beams_in_scan = set(b["beam_name"] for b in blocks if b["scan_cycle"] == sc)
        if set(BEAM_ORDER).issubset(beams_in_scan):
            complete_scans.append(sc)

    results = {
        "header": header,
        "velocity": velocity,
        "height_km": height_km,
        "physics": physics,
        "complete_scans": complete_scans,
        "scans": {},
    }

    for sc in complete_scans:
        beam_moments = {}
        for direction in BEAM_ORDER:
            try:
                beam_data, _ = read_radar_beam(filepath, beam_direction=direction, scan_cycle=sc)
            except ValueError:
                continue
            power = perform_fft(beam_data, header)
            power = remove_dc_clutter(power, n_bins=3)
            moments = compute_spectral_moments(power, velocity, header["nicoh"])
            beam_moments[direction] = moments

        if len(beam_moments) < 5:
            continue

        winds = compute_uvw(beam_moments, theta_deg=10.0)
        winds = apply_snr_filter(winds, beam_moments, threshold_db=-10.0)

        results["scans"][sc] = {
            "beam_moments": beam_moments,
            "winds": winds,
        }

    return results


# ── Cache (single-user app) ─────────────────────────────────────────────────

CACHE = {"results": None, "filepath": None}


# ── UI builders ──────────────────────────────────────────────────────────────

def _build_ui_from_results(results, filename):
    """Build status, params table, and scan selector from processed results."""
    n_scans = len(results["complete_scans"])
    status = html.P(
        [html.I(className="bi bi-check-circle-fill", style={"color": "#22c55e", "marginRight": "6px"}),
         f"{filename} \u2014 {n_scans} scans"],
        style={"color": COLORS["text"], "fontSize": "0.82rem", "margin": 0},
    )

    h = results["header"]
    ph = results["physics"]
    rows = [
        ("Radar Frequency", f"{RADAR_FREQ.get(h['radar_type'], 30e6)/1e6:.0f} MHz"),
        ("Range Bins", str(h["nrgb"])),
        ("FFT Points", str(h["nfft"])),
        ("Coherent Int.", str(h["ncoh"])),
        ("Incoherent Int.", str(h["nicoh"])),
        ("IPP", f"{h['ipp']} \u00b5s"),
        ("Range Res.", f"{ph['range_res']:.0f} m"),
        ("Height Range", f"{results['height_km'][0]:.1f} \u2013 {results['height_km'][-1]:.1f} km"),
        ("Nyquist Vel.", f"\u00b1{ph['v_max']:.1f} m/s"),
    ]
    param_rows = []
    for label, value in rows:
        param_rows.append(
            html.Div([
                html.Span(label, style={"color": COLORS["text_muted"], "fontSize": "0.78rem"}),
                html.Span(value, style={"color": COLORS["text"], "fontSize": "0.82rem", "fontWeight": "500"}),
            ], style={"display": "flex", "justifyContent": "space-between", "padding": "3px 0"})
        )
    params = html.Div(param_rows)

    scan_btns = []
    for sc in results["complete_scans"]:
        active = "active" if sc == results["complete_scans"][0] else ""
        scan_btns.append(
            html.Button(str(sc), id={"type": "scan-btn", "index": sc},
                        className=f"scan-btn {active}", n_clicks=0)
        )
    scan_container = html.Div(scan_btns, style={"display": "flex", "gap": "6px", "flexWrap": "wrap"})

    return True, status, params, scan_container


def _error_status(message):
    return html.P(message, style={"color": "#ef4444", "fontSize": "0.82rem"})


def _cleanup_previous():
    """Remove previously uploaded temp file."""
    prev = CACHE.get("filepath")
    if prev and os.path.exists(prev) and prev.startswith(UPLOAD_DIR):
        try:
            os.remove(prev)
        except OSError:
            pass


# ── Callback registration ───────────────────────────────────────────────────

def register_callbacks(app):

    @app.callback(
        Output("processed-data-flag", "data"),
        Output("upload-status", "children"),
        Output("params-table", "children"),
        Output("scan-selector-container", "children"),
        Input("upload-data", "contents"),
        Input("load-sample-btn", "n_clicks"),
        State("upload-data", "filename"),
        prevent_initial_call=True,
    )
    def on_file_load(contents, _sample_clicks, filename):
        ctx = dash.callback_context
        triggered = ctx.triggered[0]["prop_id"] if ctx.triggered else ""

        if "load-sample-btn" in triggered:
            if not os.path.exists(SAMPLE_FILE):
                return no_update, _error_status("Sample file not found"), no_update, no_update
            filepath = SAMPLE_FILE
            filename = os.path.basename(SAMPLE_FILE)
        elif contents is not None:
            # Decode uploaded file
            _, content_string = contents.split(",")
            decoded = base64.b64decode(content_string)

            # Size check
            size_mb = len(decoded) / (1024 * 1024)
            if size_mb > MAX_UPLOAD_SIZE_MB:
                return no_update, _error_status(f"File too large ({size_mb:.0f} MB, max {MAX_UPLOAD_SIZE_MB} MB)"), no_update, no_update

            _cleanup_previous()
            filepath = os.path.join(UPLOAD_DIR, filename)
            with open(filepath, "wb") as f:
                f.write(decoded)
        else:
            return no_update, no_update, no_update, no_update

        # Validate .r4 format
        is_valid, error_msg = validate_r4_file(filepath, filename=filename)
        if not is_valid:
            # Clean up invalid upload (but not the sample file)
            if filepath.startswith(UPLOAD_DIR) and os.path.exists(filepath):
                os.remove(filepath)
            return no_update, _error_status(f"Invalid file: {error_msg}"), no_update, no_update

        # Process
        try:
            results = process_file(filepath)
        except Exception as e:
            return no_update, _error_status(f"Processing error: {e}"), no_update, no_update

        CACHE["results"] = results
        CACHE["filepath"] = filepath

        return _build_ui_from_results(results, filename)

    @app.callback(
        Output("current-scan", "data"),
        Input({"type": "scan-btn", "index": dash.ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def on_scan_click(_n_clicks_list):
        ctx = dash.callback_context
        if not ctx.triggered:
            return no_update
        triggered_id = ctx.triggered[0]["prop_id"]
        btn_id = json.loads(triggered_id.rsplit(".", 1)[0])
        return btn_id["index"]

    # Client-side callback to style active scan button
    app.clientside_callback(
        """
        function(currentScan) {
            setTimeout(function() {
                document.querySelectorAll('.scan-btn').forEach(function(btn) {
                    if (parseInt(btn.textContent) === currentScan) {
                        btn.classList.add('active');
                    } else {
                        btn.classList.remove('active');
                    }
                });
            }, 50);
            return window.dash_clientside.no_update;
        }
        """,
        Output("scan-selector-container", "className"),
        Input("current-scan", "data"),
    )

    @app.callback(
        Output("main-plot", "figure"),
        Output("plot-title", "children"),
        Output("plot-subtitle", "children"),
        Input("processed-data-flag", "data"),
        Input("current-scan", "data"),
        Input("beam-selector", "value"),
    )
    def update_plot(_data_flag, scan_cycle, beam_view):
        if CACHE["results"] is None:
            return build_empty_figure(), "Doppler Profiles", "Upload a .r4 file to begin"

        results = CACHE["results"]
        height_km = results["height_km"]

        if scan_cycle not in results["scans"]:
            scan_cycle = results["complete_scans"][0] if results["complete_scans"] else None

        if scan_cycle is None:
            return build_empty_figure("No complete scan cycles found"), "Error", ""

        scan_data = results["scans"][scan_cycle]

        if beam_view == "uvw":
            fig = build_uvw_figure(scan_data, height_km)
            title = "UVW Wind Profiles"
            subtitle = f"Scan cycle {scan_cycle} \u00b7 DBS \u03b8 = 10\u00b0"
        else:
            wavelength = results["physics"]["wavelength"]
            fig = build_beam_figure(scan_data, height_km, beam_view, wavelength=wavelength)
            title = f"{beam_view.capitalize()} Beam \u2014 Doppler Profiles"
            subtitle = f"Scan cycle {scan_cycle} \u00b7 Beam ID {BEAM_IDS[beam_view]}"

        return fig, title, subtitle
