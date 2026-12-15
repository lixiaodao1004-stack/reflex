"""Admin commands.

    python -m reflex_server.manage init-db
    python -m reflex_server.manage recalc-reports
    python -m reflex_server.manage seed-demo [--username demo --password demo123]
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

from reflex_common.enums import Difficulty, Modality, TaskType

from .config import get_settings
from .main import init_database
from .security.jwt_tokens import JwtService
from .services import AuthService, ReportService, SessionService


def cmd_init_db(_args) -> None:
    init_database(get_settings())
    print("Database ready:", get_settings().database_url)


def cmd_recalc(_args) -> None:
    db = init_database(get_settings())
    with db.SessionLocal() as s:
        n = ReportService(s).recalculate_all()
    print(f"Recalculated {n} report(s)")


def cmd_seed_demo(args) -> None:
    from .demo import simulate_session
    from .repositories import UserRepository

    settings = get_settings()
    db = init_database(settings)
    with db.SessionLocal() as s:
        users = UserRepository(s)
        user = users.find_by_username(args.username)
        if user is None:
            AuthService(s, JwtService(settings)).register(args.username, args.password, None)
            user = users.find_by_username(args.username)
        svc = SessionService(s)
        start = datetime.now(timezone.utc) - timedelta(days=args.days)
        count = 0
        for i in range(args.days):
            for j, task in enumerate(TaskType):
                if (i + j) % 2:
                    continue
                skill = min(1.0, i / max(1, args.days - 1))
                modality = Modality.AUDIO if (task is not TaskType.VISUAL_SEARCH and i % 5 == 4) else Modality.VISUAL
                dto = simulate_session(task, Difficulty.MEDIUM, modality, skill=skill, seed=i * 10 + j,
                                       started_at=start + timedelta(days=i, hours=9 + j))
                if svc.upload(user.id, dto).created:
                    count += 1
    print(f"Demo user '{args.username}' (password '{args.password}') has {count} new session(s)")


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m reflex_server.manage")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db").set_defaults(fn=cmd_init_db)
    sub.add_parser("recalc-reports").set_defaults(fn=cmd_recalc)
    d = sub.add_parser("seed-demo")
    d.add_argument("--username", default="demo")
    d.add_argument("--password", default="demo123")
    d.add_argument("--days", type=int, default=14)
    d.set_defaults(fn=cmd_seed_demo)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
