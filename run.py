from __future__ import annotations

import os

from config import ENVIRONMENT
from app import app, init_db

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "5000"))
    # Never enable Werkzeug debugger in a process that handles fiscal records.
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
