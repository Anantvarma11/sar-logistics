"""Looks at a database before its first migration, and changes nothing: python -m app.preflight

It prints the names of the database and the role, but never an address, a password or a raw error.
The last line is CLEAR TO MIGRATE, or STOP with the reasons.
"""

from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy import Connection, make_url, text
from sqlalchemy.exc import DBAPIError

from app.core.database import make_engine
from app.core.settings import Settings

# Postgres gives everything that it doesn't bring itself a number from here on.
FIRST_ADDED = 16384
# The administrator role that Neon keeps for itself. Customers can't sign in with it.
NEON = "cloud_admin"

# Each list of objects, its owner column, and what to leave out because it belongs to another line.
CATALOGS = [
    ("pg_namespace", "nspowner", ""),
    ("pg_class", "relowner", "and o.relkind in ('r', 'p', 'v', 'm', 'f', 'S')"),
    ("pg_proc", "proowner", ""),
    (
        "pg_type",
        "typowner",
        # Every table and every type also has types of its own.
        "and not exists (select from pg_class c where c.oid = o.typrelid and c.relkind <> 'c')"
        " and not exists (select from pg_type e where e.typarray = o.oid)",
    ),
    ("pg_extension", "extowner", ""),
    ("pg_event_trigger", "evtowner", ""),
    ("pg_publication", "pubowner", ""),
    ("pg_foreign_server", "srvowner", ""),
    ("pg_foreign_data_wrapper", "fdwowner", ""),
    ("pg_collation", "collowner", ""),
    ("pg_operator", "oprowner", ""),
    ("pg_language", "lanowner", ""),
]
OBJECTS = " union all ".join(
    f"select '{name}'::regclass::oid as list, o.oid, o.{owner} as owner"
    f" from {name} o where o.oid >= {FIRST_ADDED} {rest}"
    for name, owner, rest in CATALOGS
) + (
    " union all select 'pg_trigger'::regclass, t.oid, c.relowner from pg_trigger t"
    f" join pg_class c on c.oid = t.tgrelid where t.oid >= {FIRST_ADDED} and not t.tgisinternal"
    " union all select 'pg_largeobject'::regclass, oid, lomowner from pg_largeobject_metadata"
)
NAMED = f"""
    select i.type, i.identity, pg_get_userbyid(o.owner)
    from ({OBJECTS}) o, lateral pg_identify_object(o.list, o.oid, 0) i
    order by i.type, i.identity
"""

REASONS = [
    ("password authentication failed", "the role or password is wrong"),
    ("failed to resolve", "the server's name can't be looked up (DNS)"),
    ("could not translate host", "the server's name can't be looked up (DNS)"),
    ("certificate verify failed", "the certificate isn't from a trusted authority"),
    ("does not match host name", "the certificate is for another server"),
    ("does not support ssl", "the server doesn't offer TLS"),
    ("channel binding", "the server doesn't offer channel binding"),
    ("does not exist", "the database or role doesn't exist"),
    # Last, because one name can have several addresses, and only one of them has to answer.
    ("timeout", "no answer in time"),
    ("refused", "the connection was refused"),
    ("unreachable", "the network can't be reached"),
]


@dataclass(frozen=True)
class Added:
    kind: str
    name: str
    owner: str


class CannotCheck(Exception):
    """A problem with a message that is safe to print."""


def explain(error: DBAPIError, address: str) -> str:
    """One of the fixed reasons. Names from the address are taken out before looking."""
    url, words = make_url(address), str(error.orig).lower()
    for part in (url.host, url.username, url.database):
        words = words.replace(part.lower(), "") if part else words
    return next((reason for word, reason in REASONS if word in words), "an unknown reason")


def connect(address: str, label: str) -> Connection:
    """Every statement runs in one transaction that Postgres itself keeps read-only."""
    engine = make_engine(address).execution_options(postgresql_readonly=True)
    try:
        return engine.connect()
    except DBAPIError as error:
        raise CannotCheck(f"no connection to the {label}: {explain(error, address)}") from None


def is_verified(connection: Connection) -> bool:
    """Asks the open connection itself, not the settings."""
    driver = connection.connection.driver_connection
    mode = driver.info.get_parameters().get("sslmode")
    return bool(driver.pgconn.ssl_in_use) and mode == "verify-full"


def identity(connection: Connection) -> tuple:
    query = """select current_database(), pg_postmaster_start_time(),
        (select oid from pg_database where datname = current_database())"""
    return tuple(connection.execute(text(query)).one())


def find_added(connection: Connection) -> list[Added]:
    return [Added(*row) for row in connection.execute(text(NAMED))]


def find_databases(connection: Connection) -> list[Added]:
    query = f"""select 'database', datname, pg_get_userbyid(datdba) from pg_database
        where datname <> current_database() and oid >= {FIRST_ADDED} order by datname"""
    return [Added(*row) for row in connection.execute(text(query))]


def alembic_versions(connection: Connection) -> list[str]:
    """From a version table in any schema."""
    query = """select quote_ident(n.nspname) || '.alembic_version' from pg_class c
        join pg_namespace n on n.oid = c.relnamespace
        where c.relname = 'alembic_version' and c.relkind = 'r' order by 1"""
    found = []
    for table in connection.scalars(text(query)).all():
        if connection.scalar(text("select has_table_privilege(:t, 'select')"), {"t": table}):
            versions = connection.scalars(text(f"select version_num from {table}")).all()
            found.append(f"{table}: {', '.join(versions) or 'empty'}")
        else:
            found.append(f"{table}: can't be read")
    return found


def show(title: str, lines: list[str]) -> None:
    print(f"\n{title}: {len(lines) or 'none'}")
    for line in lines:
        print(f"  {line}")


def inspect(pooled: Connection, direct: Connection) -> list[str]:
    """Prints what is there, and returns every reason to stop."""
    reasons = []
    facts = direct.execute(
        text("""select current_database(), current_user, current_setting('server_version'),
            current_setting('transaction_read_only') = 'on',
            has_schema_privilege('public', 'create')""")
    ).one()
    database, role, version, is_read_only, may_create = facts
    verified = is_verified(pooled) and is_verified(direct)
    same = identity(pooled) == identity(direct)
    print("Login: ok, with both addresses")
    print(f"Verified certificate: {'yes, on both' if verified else 'NO'}")
    print(f"Database: {database}\nRole: {role}\nPostgres: {version}")
    print(f"Read-only transaction: {'yes' if is_read_only else 'NO'}")
    print(f"Both addresses reach the same database: {'yes' if same else 'NOT PROVEN'}")

    everything = find_added(direct) + find_databases(direct)
    neon = [item for item in everything if item.owner == NEON]
    others = [item for item in everything if item.owner != NEON]
    versions = alembic_versions(direct)
    show("Not part of Postgres", [f"{i.kind} {i.name} (owner {i.owner})" for i in others])
    show(f"Made by Neon's own role {NEON}", [f"{i.kind} {i.name}" for i in neon])
    show("Alembic versions", versions)
    if neon:
        print("  Judge the objects made by Neon yourself. They don't change the last line.")

    if not verified:
        reasons.append("the certificate wasn't checked")
    if not is_read_only:
        reasons.append("the transaction wasn't read-only")
    if not same:
        reasons.append("the two addresses may lead to different databases")
    if not may_create:
        reasons.append("this role may not create tables")
    if versions:
        reasons.append("migrations have run here before")
    if others:
        reasons.append(f"it isn't empty, see the list above ({len(others)})")
    return reasons


def check() -> list[str]:
    try:
        settings = Settings()
    except ValidationError as error:
        problems = [f"{'.'.join(map(str, e['loc']))} {e['msg']}".strip() for e in error.errors()]
        raise CannotCheck(f"the settings aren't valid: {'; '.join(problems)}") from None
    if not settings.is_production:
        raise CannotCheck("APP_ENV isn't production, so the certificate wouldn't be checked")
    if not settings.database_url_unpooled:
        raise CannotCheck("DATABASE_URL_UNPOOLED isn't set")
    with connect(settings.database_url, "pooled address") as pooled:
        with connect(settings.database_url_unpooled, "direct address") as direct:
            return inspect(pooled, direct)  # leaving rolls both transactions back


def main() -> int:
    try:
        reasons = check()
    except CannotCheck as problem:
        reasons = [str(problem)]
    except Exception as error:
        # The text of an unexpected error could hold part of an address.
        reasons = [f"the check failed ({type(error).__name__})"]
    print(f"\nSTOP: {'; '.join(reasons)}" if reasons else "\nCLEAR TO MIGRATE")
    return 1 if reasons else 0


if __name__ == "__main__":
    raise SystemExit(main())
