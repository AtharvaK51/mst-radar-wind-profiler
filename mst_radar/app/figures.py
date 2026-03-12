import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from mst_radar.app.config import COLORS, PLOT_TEMPLATE


def build_beam_figure(scan_data, height_km, beam_name, wavelength=10.0):
    """4-panel plot for a single beam: Doppler Frequency, Velocity, Spread, SNR."""
    moments = scan_data["beam_moments"][beam_name]

    snr = moments["snr_db"]
    vel = moments["radial_velocity"]
    width = moments["spectral_width"]
    freq = 2.0 * vel / wavelength  # Doppler frequency shift (Hz)

    fig = make_subplots(
        rows=1, cols=4,
        shared_yaxes=True,
        horizontal_spacing=0.04,
        subplot_titles=["Doppler Frequency", "Doppler Velocity", "Doppler Spread", "SNR (dB)"],
    )

    # Doppler Frequency
    valid = ~np.isnan(freq)
    fig.add_trace(go.Scatter(
        x=freq[valid], y=height_km[valid], name="Frequency",
        line=dict(color=COLORS["freq"], width=1.5), marker=dict(size=3, color=COLORS["freq"]),
        mode="lines+markers",
    ), row=1, col=1)

    # Doppler Velocity
    valid = ~np.isnan(vel)
    fig.add_trace(go.Scatter(
        x=vel[valid], y=height_km[valid], name="Velocity",
        line=dict(color=COLORS["velocity"], width=1.5), marker=dict(size=3, color=COLORS["velocity"]),
        mode="lines+markers",
    ), row=1, col=2)

    # Doppler Spread
    valid = ~np.isnan(width)
    fig.add_trace(go.Scatter(
        x=width[valid], y=height_km[valid], name="Spread",
        line=dict(color=COLORS["spread"], width=1.5), marker=dict(size=3, color=COLORS["spread"]),
        mode="lines+markers",
    ), row=1, col=3)

    # SNR
    valid = ~np.isnan(snr)
    fig.add_trace(go.Scatter(
        x=snr[valid], y=height_km[valid], name="SNR",
        line=dict(color=COLORS["snr"], width=1.5), marker=dict(size=3, color=COLORS["snr"]),
        mode="lines+markers",
    ), row=1, col=4)

    fig.update_layout(
        template=PLOT_TEMPLATE,
        height=None,
        margin=dict(l=60, r=20, t=40, b=50),
        showlegend=True,
        legend=dict(
            orientation="h", yanchor="bottom", y=1.04, xanchor="center", x=0.5,
            font=dict(size=11),
        ),
    )
    fig.update_yaxes(title_text="Height (km)", row=1, col=1)
    fig.update_xaxes(title_text="Hz", row=1, col=1)
    fig.update_xaxes(title_text="m/s", row=1, col=2)
    fig.update_xaxes(title_text="m/s", row=1, col=3)
    fig.update_xaxes(title_text="dB", row=1, col=4)

    for ann in fig.layout.annotations:
        ann.font = dict(size=12, color=COLORS["text"])

    return fig


def build_uvw_figure(scan_data, height_km):
    """4-panel plot: U, V, W, Wind Speed."""
    winds = scan_data["winds"]

    fig = make_subplots(
        rows=1, cols=4,
        shared_yaxes=True,
        horizontal_spacing=0.04,
        subplot_titles=["U (Zonal)", "V (Meridional)", "W (Vertical)", "Wind Speed"],
    )

    panels = [
        ("U", COLORS["U"], "U"),
        ("V", COLORS["V"], "V"),
        ("W", COLORS["W"], "W"),
        ("wind_speed", COLORS["wind_speed"], "Speed"),
    ]

    for i, (key, color, name) in enumerate(panels, 1):
        data = winds[key]
        valid = ~np.isnan(data)
        fig.add_trace(go.Scatter(
            x=data[valid], y=height_km[valid], name=name,
            line=dict(color=color, width=1.5), marker=dict(size=3, color=color),
            mode="lines+markers",
        ), row=1, col=i)

    fig.update_layout(
        template=PLOT_TEMPLATE,
        height=None,
        margin=dict(l=60, r=20, t=40, b=50),
        showlegend=True,
        legend=dict(
            orientation="h", yanchor="bottom", y=1.04, xanchor="center", x=0.5,
            font=dict(size=11),
        ),
    )
    fig.update_yaxes(title_text="Height (km)", row=1, col=1)
    for i in range(1, 5):
        fig.update_xaxes(title_text="m/s", row=1, col=i)

    for ann in fig.layout.annotations:
        ann.font = dict(size=12, color=COLORS["text"])

    return fig


def build_empty_figure(message="Upload a .r4 file to begin"):
    fig = go.Figure()
    fig.update_layout(
        template=PLOT_TEMPLATE,
        height=None,
        margin=dict(l=60, r=20, t=40, b=50),
        annotations=[dict(
            text=message, xref="paper", yref="paper", x=0.5, y=0.5,
            showarrow=False, font=dict(size=16, color=COLORS["text_muted"]),
        )],
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
    )
    return fig
