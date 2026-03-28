#!/usr/bin/env python3
"""Startup script for College AI Agent Backend."""

import sys
from pathlib import Path

import uvicorn


def main() -> int:
    app_dir = Path(__file__).parent
    project_root = app_dir.parent

    # Ensure `app` package is importable when running this file directly.
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    env_file = project_root / ".env"
    env_template = project_root / ".env.template"

    if not env_file.exists() and env_template.exists():
        env_file.write_text(env_template.read_text())
        print("Created .env from .env.template")

    print("Starting College AI Agent Backend")
    print(f"Project root: {project_root}")
    print("Server: http://127.0.0.1:8000")
    print("Docs: http://127.0.0.1:8000/docs")

    try:
        uvicorn.run(
            "app.main:app",
            host="127.0.0.1",
            port=8000,
            reload=False,
            log_level="info",
            access_log=True,
        )
    except KeyboardInterrupt:
        print("Shutting down")
    except Exception as exc:
        print(f"Error starting server: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
