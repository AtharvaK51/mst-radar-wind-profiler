from dash import dcc, html
import dash_bootstrap_components as dbc

from mst_radar.app.config import COLORS


def make_upload_card():
    return dbc.Card(
        dbc.CardBody([
            dcc.Upload(
                id="upload-data",
                children=html.Div([
                    html.I(className="bi bi-cloud-arrow-up", style={"fontSize": "2rem", "color": COLORS["accent"]}),
                    html.P("Drop .r4 file here", style={"margin": "8px 0 2px", "fontWeight": "500", "color": COLORS["text"]}),
                    html.P("or click to browse", style={"margin": 0, "fontSize": "0.8rem", "color": COLORS["text_muted"]}),
                ]),
                style={
                    "border": f"2px dashed {COLORS['card_border']}",
                    "borderRadius": "10px",
                    "textAlign": "center",
                    "padding": "24px 16px",
                    "cursor": "pointer",
                    "transition": "border-color 0.2s",
                },
                style_active={
                    "border": f"2px dashed {COLORS['accent']}",
                    "borderRadius": "10px",
                    "textAlign": "center",
                    "padding": "24px 16px",
                    "cursor": "pointer",
                },
                multiple=False,
            ),
            html.Div(id="upload-status", style={"marginTop": "10px", "textAlign": "center"}),
            dbc.Button(
                [html.I(className="bi bi-file-earmark-binary", style={"marginRight": "6px"}), "Load Sample File"],
                id="load-sample-btn",
                color="link",
                size="sm",
                style={"color": COLORS["text_muted"], "fontSize": "0.78rem", "padding": "4px 0", "textDecoration": "none"},
            ),
        ]),
        style={"backgroundColor": COLORS["card"], "border": f"1px solid {COLORS['card_border']}", "borderRadius": "12px"},
    )


def make_params_card():
    return dbc.Card(
        dbc.CardBody([
            html.H6("System Parameters", style={"color": COLORS["text"], "marginBottom": "12px", "fontWeight": "600"}),
            html.Div(id="params-table"),
        ]),
        style={"backgroundColor": COLORS["card"], "border": f"1px solid {COLORS['card_border']}", "borderRadius": "12px"},
    )


def make_controls_card():
    return dbc.Card(
        dbc.CardBody([
            html.H6("Scan Cycle", style={"color": COLORS["text"], "marginBottom": "8px", "fontWeight": "600"}),
            html.Div(id="scan-selector-container", children=[
                html.P("Upload a file first", style={"color": COLORS["text_muted"], "fontSize": "0.85rem"}),
            ]),
            html.Hr(style={"borderColor": COLORS["card_border"], "margin": "16px 0"}),
            html.H6("View", style={"color": COLORS["text"], "marginBottom": "8px", "fontWeight": "600"}),
            dbc.RadioItems(
                id="beam-selector",
                options=[
                    {"label": "UVW Winds", "value": "uvw"},
                    {"label": "East", "value": "east"},
                    {"label": "West", "value": "west"},
                    {"label": "Zenith", "value": "zenith"},
                    {"label": "North", "value": "north"},
                    {"label": "South", "value": "south"},
                ],
                value="uvw",
                className="beam-radio",
            ),
        ]),
        style={"backgroundColor": COLORS["card"], "border": f"1px solid {COLORS['card_border']}", "borderRadius": "12px"},
    )


def make_sidebar():
    return html.Div([
        html.Div([
            html.H4("MST Radar", style={"fontWeight": "700", "color": COLORS["text"], "margin": 0}),
            html.P("Wind Profiler", style={"color": COLORS["accent"], "fontSize": "0.85rem", "margin": 0, "fontWeight": "500"}),
        ], style={"marginBottom": "20px"}),
        make_upload_card(),
        html.Div(style={"height": "12px"}),
        make_params_card(),
        html.Div(style={"height": "12px"}),
        make_controls_card(),
        html.Div(style={"height": "12px"}),
        html.Div([
            html.P(
                "NARL, Gadanki (13.5\u00b0N, 79.2\u00b0E)",
                style={"color": COLORS["text_muted"], "fontSize": "0.75rem", "margin": 0, "textAlign": "center"},
            ),
            html.P(
                "30 MHz MST Radar \u00b7 DBS Mode",
                style={"color": COLORS["text_muted"], "fontSize": "0.75rem", "margin": 0, "textAlign": "center"},
            ),
        ], style={"marginTop": "auto", "paddingTop": "12px"}),
    ], style={
        "width": "280px",
        "minWidth": "280px",
        "padding": "20px",
        "backgroundColor": COLORS["card"],
        "borderRight": f"1px solid {COLORS['card_border']}",
        "display": "flex",
        "flexDirection": "column",
        "height": "100vh",
        "overflowY": "auto",
    })


def make_main_panel():
    return html.Div([
        html.Div([
            html.H5(id="plot-title", children="Doppler Profiles",
                     style={"color": COLORS["text"], "fontWeight": "600", "margin": 0}),
            html.P(id="plot-subtitle", children="Upload a .r4 file to begin",
                    style={"color": COLORS["text_muted"], "fontSize": "0.85rem", "margin": 0}),
        ], style={"padding": "20px 28px 0"}),
        dcc.Loading(
            id="loading-plots",
            type="dot",
            color=COLORS["accent"],
            children=html.Div(
                dcc.Graph(
                    id="main-plot",
                    config={"displayModeBar": True, "displaylogo": False,
                            "modeBarButtonsToRemove": ["lasso2d", "select2d"]},
                    style={"height": "calc(100vh - 80px)"},
                ),
                style={"padding": "8px 16px 16px"},
            ),
        ),
    ], style={
        "flex": 1,
        "backgroundColor": COLORS["bg"],
        "height": "100vh",
        "overflowY": "auto",
    })


def build_layout():
    return html.Div([
        dcc.Store(id="processed-data-flag"),
        dcc.Store(id="current-scan", data=1),
        make_sidebar(),
        make_main_panel(),
    ], style={
        "display": "flex",
        "height": "100vh",
        "fontFamily": "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
        "backgroundColor": COLORS["bg"],
        "color": COLORS["text"],
        "overflow": "hidden",
    })


def get_index_string():
    return '''
<!DOCTYPE html>
<html>
<head>
    {%metas%}
    <title>{%title%}</title>
    {%favicon%}
    {%css%}
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { margin: 0; overflow: hidden; }
        .beam-radio .form-check {
            padding: 6px 12px;
            margin: 3px 0;
            border-radius: 8px;
            transition: background-color 0.15s;
        }
        .beam-radio .form-check:hover {
            background-color: rgba(108, 156, 252, 0.08);
        }
        .beam-radio .form-check-input:checked {
            background-color: ''' + COLORS["accent"] + ''';
            border-color: ''' + COLORS["accent"] + ''';
        }
        .beam-radio .form-check-label {
            font-size: 0.88rem;
            cursor: pointer;
            color: ''' + COLORS["text"] + ''';
        }
        .scan-btn {
            width: 36px;
            height: 36px;
            border-radius: 8px;
            border: 1px solid ''' + COLORS["card_border"] + ''';
            background: transparent;
            color: ''' + COLORS["text_muted"] + ''';
            font-size: 0.85rem;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.15s;
            display: inline-flex;
            align-items: center;
            justify-content: center;
        }
        .scan-btn:hover {
            border-color: ''' + COLORS["accent"] + ''';
            color: ''' + COLORS["accent"] + ''';
        }
        .scan-btn.active {
            background: ''' + COLORS["accent"] + ''';
            border-color: ''' + COLORS["accent"] + ''';
            color: #fff;
        }
        ::-webkit-scrollbar { width: 6px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.1); border-radius: 3px; }
    </style>
</head>
<body>
    {%app_entry%}
    <footer>
        {%config%}
        {%scripts%}
        {%renderer%}
    </footer>
</body>
</html>
'''
