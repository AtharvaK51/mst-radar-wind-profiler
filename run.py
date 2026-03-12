#!/usr/bin/env python3
"""Entry point for the MST Radar Visualizer web application."""

import os
from mst_radar.app import create_app

app = create_app()

if __name__ == "__main__":
    debug = os.environ.get("DEBUG", "1") == "1"
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8050"))
    app.run(debug=debug, host=host, port=port)
