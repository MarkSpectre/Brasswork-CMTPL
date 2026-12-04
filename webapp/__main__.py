"""Allow ``python -m webapp``."""

from __future__ import annotations

import os

from .app import create_app


def main() -> None:
    app = create_app()
    port = int(os.environ.get("PORT", "5000"))
    # The Flask reloader would import this module twice; keep it off by default.
    app.run(host="127.0.0.1", port=port, debug=False)


if __name__ == "__main__":
    main()
