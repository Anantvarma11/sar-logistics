"""Commands run by hand from a trusted machine: python -m app.cli <command>"""

import argparse
import getpass
import sys
from pathlib import Path

from sqlalchemy import distinct, func, make_url, select
from sqlalchemy.orm import Session

from app.access.permissions import BUILT_IN_ROLES
from app.access.users import add_user, change_roles, roles_of, set_shared
from app.audit import about_user, record
from app.auth.passwords import (
    MIN_PASSWORD_LENGTH,
    generate_password,
    hash_password,
    password_problem,
)
from app.auth.service import find_user, normalize_username
from app.auth.sessions import revoke_user_sessions
from app.core.clock import utc_now
from app.core.database import get_engine
from app.core.errors import AppError, describe_failure
from app.core.logging import configure_logging, log_event
from app.core.settings import get_settings
from app.models import DataIssue, Role, User
from app.org.projects import REVIEW_PROJECT_ID, get_project, give_access
from app.org.samples import add_samples, remove_samples
from app.pipeline import ImportRequest, import_file
from app.validation.rules import RULES


class CommandError(Exception):
    """A problem to show to the person running the command."""


def ask_for_password(username: str) -> str:
    password = getpass.getpass(f"Password (at least {MIN_PASSWORD_LENGTH} characters): ")
    if problem := password_problem(password, normalize_username(username)):
        raise CommandError(problem)
    if getpass.getpass("Repeat the password: ") != password:
        raise CommandError("The passwords don't match.")
    return password


def get_role(db: Session, key: str) -> Role:
    role = db.scalar(select(Role).where(Role.key == key, Role.is_system))
    if role is None:
        raise CommandError(f"There is no such role. Choose one of: {', '.join(BUILT_IN_ROLES)}.")
    return role


def get_user(db: Session, username: str) -> User:
    user = find_user(db, username)
    if user is None:
        raise CommandError("There is no user with that username.")
    return user


def create_user(
    db: Session, username: str, display_name: str, role: str, shared: bool, generate: bool
) -> str:
    chosen_role = get_role(db, role)
    if find_user(db, username):
        raise CommandError("That username already exists. Use set-password to change its password.")
    password = generate_password() if generate else ask_for_password(username)
    user, _ = add_user(
        db, None, username, display_name, [chosen_role.id], utc_now(),
        password=password, is_shared=shared,
    )  # fmt: skip
    project = get_project(db, REVIEW_PROJECT_ID)
    give_access(db, None, project, user, utc_now())
    db.commit()
    kind = "shared account" if shared else "user"
    done = f"Created the {kind} {normalize_username(username)} with the role {chosen_role.name}."
    done += f"\nThey can open the project {project.name}."
    if generate:
        done += f"\nPassword, shown only this once: {password}"
    return done


def set_password(db: Session, username: str) -> str:
    user = get_user(db, username)
    if user.is_sample:
        raise CommandError("A sample user can never sign in.")
    user.password_hash = hash_password(ask_for_password(username))
    user.password_changed_at = now = utc_now()
    user.must_change_password = False
    revoke_user_sessions(db, user, now)
    record(db, None, "user.password_reset", about_user(user), now)
    db.commit()
    return "Password changed. All of this user's sessions have ended."


def grant_role(db: Session, username: str, role: str) -> str:
    user, chosen = get_user(db, username), get_role(db, role)
    held = [held.id for held in roles_of(db, user.id)]
    if chosen.id in held:
        return f"{user.username} already has the role {chosen.name}."
    change_roles(db, None, user, [*held, chosen.id], utc_now())
    db.commit()
    return f"{user.username} now has the role {chosen.name}."


def mark_shared(db: Session, username: str, shared: bool) -> str:
    user = get_user(db, username)
    set_shared(db, user, shared, utc_now())
    return f"{user.username} is {'now' if shared else 'no longer'} marked as a shared account."


def load_shared_file(db: Session, path: Path, sheet: str | None, amounts_are_inr: bool) -> str:
    """Load the shared dataset. It has no owner, so the website can show it but not change it."""
    if not path.is_file():
        raise CommandError("There is no file at that path.")
    request = ImportRequest(
        path.read_bytes(), path.name, None, sheet=sheet, amounts_are_inr=amounts_are_inr
    )
    result = import_file(db, request, utc_now())
    batch = result.batch
    counts = db.execute(
        select(
            DataIssue.rule_code,
            func.count(distinct(DataIssue.raw_record_id))
            + func.count().filter(DataIssue.raw_record_id.is_(None)),
        )
        .where(DataIssue.batch_id == batch.id)
        .group_by(DataIssue.rule_code)
        .order_by(DataIssue.rule_code)
    ).all()
    lines = [
        f"Batch {batch.id} ({'already loaded, reused' if result.reused else 'new'})",
        f"Rows received {batch.rows_received} = accepted {batch.rows_accepted}"
        f" + excluded {batch.rows_excluded} + held {batch.rows_held}",
        f"Rows that arrived clean: {batch.rows_arrived_clean}",
        *(f"{code} {RULES[code].title}: {count}" for code, count in counts),
    ]
    return "\n".join(lines)


def run(db: Session, options: argparse.Namespace) -> str:
    match options.command:
        case "create-user":
            return create_user(
                db, options.username, options.display_name, options.role, options.shared,
                options.generate_password,
            )  # fmt: skip
        case "set-password":
            return set_password(db, options.username)
        case "grant-role":
            return grant_role(db, options.username, options.role)
        case "seed-sample-org":
            add_samples(db, utc_now())
            return "Added 2 business units, 2 teams, 4 users and 2 access requests, all samples."
        case "remove-sample-org":
            return remove_samples(db, utc_now())
        case "set-shared":
            return mark_shared(db, options.username, not options.off)
        case _:
            return load_shared_file(db, options.path, options.sheet, options.amounts_are_inr)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-user", help="create an account")
    create.add_argument("--username", required=True)
    create.add_argument("--display-name", default="SAR Reviewer")
    create.add_argument("--role", default="reviewer", choices=BUILT_IN_ROLES)
    create.add_argument("--shared", action="store_true", help="several people will use it")
    create.add_argument("--generate-password", action="store_true", help="print a strong one once")
    change = commands.add_parser("set-password", help="change a password and end its sessions")
    change.add_argument("--username", required=True)
    grant = commands.add_parser("grant-role", help="give a user a built-in role")
    grant.add_argument("--username", required=True)
    grant.add_argument("--role", required=True, choices=BUILT_IN_ROLES)
    shared = commands.add_parser("set-shared", help="mark an account that several people use")
    shared.add_argument("--username", required=True)
    shared.add_argument("--off", action="store_true", help="it belongs to one person again")
    commands.add_parser("seed-sample-org", help="add fictional teams and people, all labelled")
    commands.add_parser("remove-sample-org", help="remove them again")
    load = commands.add_parser("import-file", help="load a file as the shared dataset")
    load.add_argument("path", type=Path)
    load.add_argument("--sheet")
    load.add_argument("--amounts-are-inr", action="store_true")
    options = parser.parse_args(arguments)
    configure_logging()

    settings = get_settings()
    try:
        # Say which database is about to change, without printing its address.
        host = make_url(settings.database_url).host
        print(f"Database: {'local' if host in ('localhost', '127.0.0.1') else 'REMOTE'}")
        with Session(get_engine()) as db:
            print(run(db, options))
    except (CommandError, AppError) as problem:
        print(getattr(problem, "message", problem), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped before it finished.", file=sys.stderr)
        return 130
    except Exception as exc:
        log_event("command_failed", **describe_failure(exc))
        print("The command failed. The error's text is hidden: it can quote rows.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
