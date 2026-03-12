import dash
import dash_bootstrap_components as dbc

from mst_radar.app.layout import build_layout, get_index_string
from mst_radar.app.callbacks import register_callbacks


def create_app():
    """Factory function to create and configure the Dash application."""
    app = dash.Dash(
        __name__,
        external_stylesheets=[dbc.themes.SLATE],
        title="MST Radar Visualizer",
        suppress_callback_exceptions=True,
    )

    app.layout = build_layout()
    app.index_string = get_index_string()
    register_callbacks(app)

    return app
