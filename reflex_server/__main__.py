"""Run the server:  python -m reflex_server [--host 0.0.0.0] [--port 8000]

For HTTPS pass --ssl-certfile and --ssl-keyfile (the client then uses
https://host:port as its server URL).
"""
from __future__ import annotations

import argparse
import logging

import uvicorn


def main() -> None:
    p = argparse.ArgumentParser(description="Reflex application server")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--reload", action="store_true", help="auto-reload on code changes (development)")
    p.add_argument("--ssl-certfile")
    p.add_argument("--ssl-keyfile")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run(
        "reflex_server.main:create_app", factory=True,
        host=args.host, port=args.port, reload=args.reload,
        ssl_certfile=args.ssl_certfile, ssl_keyfile=args.ssl_keyfile,
    )


if __name__ == "__main__":
    main()
