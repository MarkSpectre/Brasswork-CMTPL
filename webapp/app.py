"""Flask application factory.

Serves the JSON API and the built React frontend.
"""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, send_from_directory

from . import __version__
from .db import init_db
from .routes import api


def create_app(*, output_dir: str | Path | None = None, db_path: str | Path | None = None) -> Flask:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except Exception:
        pass

    app = Flask(__name__, static_folder=None)

    try:
        from flask_cors import CORS
    except ImportError:  # pragma: no cover
        CORS = None
    if CORS is not None:
        CORS(app, resources={r"/api/*": {"origins": ["http://127.0.0.1:5173", "http://localhost:5173"]}})

    resolved_output = Path(output_dir or os.environ.get("OUTPUT_DIR", "output")).resolve()
    resolved_db = Path(db_path or os.environ.get("REVIEW_DB", "review.db")).resolve()
    dist_dir = Path(__file__).resolve().parent / "frontend" / "dist"

    app.config["OUTPUT_DIR"] = resolved_output
    app.config["REVIEW_DB"] = resolved_db
    app.config["DIST_DIR"] = dist_dir
    app.config["APP_VERSION"] = __version__

    init_db(resolved_db)
    app.register_blueprint(api, url_prefix="/api")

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
        if path.startswith("api/"):
            return jsonify({"error": "not found"}), 404
        if (dist_dir / "index.html").is_file():
            return send_from_directory(dist_dir, "index.html")
        return jsonify({"error": "not found"}), 404

    return app
