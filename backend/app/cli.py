"""Commands run by hand from a trusted machine: python -m app.cli <command>"""

import argparse
import getpass
import sys

from sqlalchemy import make_url
from sqlalchemy.orm import Session

from app.auth.passwords import MIN_PASSWORD_LENGTH, hash_password
from app.auth.service import find_user, normalize_username
from app.auth.sessions import revoke_user_sessions
from app.core.clock import utc_now
from app.core.database import get_engine
from app.core.settings import get_settings
from app.models import User


class CommandError(Exception):
    """A problem to show to the person running the command."""


def ask_for_password() -> str:
    password = getpass.getpass(f"Password (at least {MIN_PASSWORD_LENGTH} characters): ")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise CommandError(f"The password needs at least {MIN_PASSWORD_LENGTH} characters.")
    if getpass.getpass("Repeat the password: ") != password:
        raise CommandError("The passwords don't match.")
    return password


def create_user(db: Session, username: str, display_name: str) -> str:
    username = normalize_username(username)
    if not username or len(username) > 64:
        raise CommandError("The username needs 1 to 64 characters.")
    if find_user(db, username):
        raise CommandError("That username already exists. Use set-password to change its password.")
    now = utc_now()
    password_hash = hash_password(ask_for_password())
    db.add(
        User(
            username=username,
            display_name=display_name,
            password_hash=password_hash,
            created_at=now,
            password_changed_at=now,
        )
    )
    db.commit()
    return "User created."


def set_password(db: Session, username: str) -> str:
    user = find_user(db, username)
    if user is None:
        raise CommandError("There is no user with that username.")
    user.password_hash = hash_password(ask_for_password())
    user.password_changed_at = now = utc_now()
    revoke_user_sessions(db, user, now)
    db.commit()
    return "Password changed. All of this user's sessions have ended."


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-user", help="create an account")
    create.add_argument("--username", required=True)
    create.add_argument("--display-name", default="SAR Reviewer")
    change = commands.add_parser("set-password", help="change a password and end its sessions")
    change.add_argument("--username", required=True)
    options = parser.parse_args(arguments)

    # Say which database is about to change, without printing its address.
    host = make_url(get_settings().database_url).host
    print(f"Database: {'local' if host in ('localhost', '127.0.0.1') else 'REMOTE'}")
    try:
        with Session(get_engine()) as db:
            if options.command == "create-user":
                print(create_user(db, options.username, options.display_name))
            else:
                print(set_password(db, options.username))
    except CommandError as problem:
        print(problem, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
