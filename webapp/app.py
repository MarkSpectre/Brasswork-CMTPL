"""Flask application factory.

Phase 0 exposes a health check and serves the React build when one exists.
Phase 6 adds the review API and SQLite decision store.
"""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, send_from_directory

from . import __version__


def create_app() -> Flask:
    app = Flask(__name__, static_folder=None)

    try:
        from flask_cors import CORS
    except ImportError:  # pragma: no cover - Flask-CORS is in requirements
        CORS = None
    if CORS is not None:
        # Development only: Vite runs on 5173 and proxies /api, but allow a
        # direct browser call too. Tighten this before any real deployment.
        CORS(app, resources={r"/api/*": {"origins": ["http://127.0.0.1:5173", "http://localhost:5173"]}})

    output_dir = Path(os.environ.get("OUTPUT_DIR", "output")).resolve()
    dist_dir = Path(__file__).resolve().parent / "frontend" / "dist"

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "version": __version__})

    @app.get("/api/meta")
    def meta():
        run_meta = output_dir / "run_meta.json"
        return jsonify(
            {
                "status": "scaffold",
                "version": __version__,
                "output_dir": str(output_dir),
                "run_meta_present": run_meta.is_file(),
                "build_present": (dist_dir / "index.html").is_file(),
            }
        )

    @app.get("/")
    def index():
        if (dist_dir / "index.html").is_file():
            return send_from_directory(dist_dir, "index.html")
        return (
            "<h1>Brasswork review tool</h1>"
            "<p>The React build is not present yet. Run "
            "<code>npm install &amp;&amp; npm run build</code> in "
            "<code>webapp/frontend</code>, or use the Vite dev server.</p>",
            200,
        )

    @app.get("/<path:path>")
    def static_files(path: str):
        candidate = dist_dir / path
        if candidate.is_file():
            return send_from_directory(dist_dir, path)
        # Single-page app fallback for client-side routes.
        if (dist_dir / "index.html").is_file():
            return send_from_directory(dist_dir, "index.html")
        return jsonify({"error": "not found"}), 404

    return app
