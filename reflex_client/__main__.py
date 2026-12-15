"""Start the desktop client:  python -m reflex_client [--server URL]"""
from __future__ import annotations

import argparse
import logging


def main() -> None:
    from .config import ClientConfig

    p = argparse.ArgumentParser(description="Reflex desktop client")
    p.add_argument("--server", help="server URL, e.g. http://127.0.0.1:8000 or https://reflex.example.org")
    p.add_argument("--data-dir", help="where local data is kept (default ~/.reflex)")
    p.add_argument("--no-audio", action="store_true", help="disable the audio backend")
    p.add_argument("--feedback", action="store_true", help="show feedback after every real trial too")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    cfg = ClientConfig()
    if args.server:
        cfg.server_url = args.server
    if args.data_dir:
        from pathlib import Path
        cfg.data_dir = Path(args.data_dir).expanduser()
    if args.no_audio:
        cfg.audio_enabled = False
    if args.feedback:
        cfg.feedback_in_test = True

    try:
        from .ui.app import ReflexApp
    except ImportError as e:  # pragma: no cover
        raise SystemExit(f"Tkinter is not available ({e}). On Linux install it with "
                         "'sudo apt install python3-tk'.")
    app = ReflexApp(cfg)
    # A saved server URL wins unless --server was given explicitly.
    if args.server:
        saved = app.auth_store.load()
        if saved and saved.server_url != args.server:
            saved.server_url, saved.token = args.server, None
            app.auth_store.save(saved)
    app.run()


if __name__ == "__main__":
    main()
