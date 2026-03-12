import os
import tempfile

import plotly.graph_objects as go


# ── Upload settings ──────────────────────────────────────────────────────────

MAX_UPLOAD_SIZE_MB = 200
UPLOAD_DIR = tempfile.mkdtemp(prefix="mst_radar_")
SAMPLE_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "3AU2022SHT1.r4")


# ── Color palette ────────────────────────────────────────────────────────────

COLORS = {
    "bg": "#1a1d23",
    "card": "#242830",
    "card_border": "#2d323c",
    "text": "#e2e8f0",
    "text_muted": "#8892a4",
    "accent": "#6c9cfc",
    "accent_hover": "#8bb4ff",
    "east": "#f97316",
    "west": "#a855f7",
    "zenith": "#6c9cfc",
    "north": "#22c55e",
    "south": "#ef4444",
    "freq": "#6c9cfc",
    "velocity": "#f472b6",
    "spread": "#34d399",
    "snr": "#c084fc",
    "U": "#f97316",
    "V": "#22c55e",
    "W": "#6c9cfc",
    "wind_speed": "#ef4444",
}


# ── Plotly template ──────────────────────────────────────────────────────────

PLOT_TEMPLATE = go.layout.Template(
    layout=go.Layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text_muted"], size=11),
        xaxis=dict(
            gridcolor="rgba(255,255,255,0.06)",
            zerolinecolor="rgba(255,255,255,0.12)",
            zerolinewidth=1,
        ),
        yaxis=dict(
            gridcolor="rgba(255,255,255,0.06)",
            zerolinecolor="rgba(255,255,255,0.12)",
            zerolinewidth=1,
        ),
    )
)
