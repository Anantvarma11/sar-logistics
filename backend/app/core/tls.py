"""In production the app talks to Postgres only after checking the server's certificate."""

import ssl

import certifi
from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError

# verify-full checks that a known authority signed the certificate, and that it names this server.
# Without gssencmode=disable, a Kerberos ticket on the computer would replace TLS and that check.
STRICT = {"sslmode": "verify-full", "channel_binding": "require", "gssencmode": "disable"}
# Everything else in the address is dropped, so nothing there can weaken the settings above.
KEPT = {"options", "application_name", "connect_timeout"}


def verified(address: str) -> str:
    """The same address with the strict settings, whatever it asked for itself.

    The messages never repeat the address, because it holds the password.
    """
    try:
        url = make_url(address)
    except (ArgumentError, ValueError):
        raise ValueError("The database address can't be read.") from None
    if not url.host:  # it would be a socket on this computer, where Postgres ignores sslmode
        raise ValueError("The database address must name a server.")
    trusted = certifi.where()
    try:
        ssl.create_default_context(cafile=trusted)
    except (OSError, ssl.SSLError):
        raise ValueError("The list of trusted certificate authorities can't be read.") from None
    query = {name: value for name, value in url.query.items() if name in KEPT}
    strict = url.set(query=query | STRICT | {"sslrootcert": trusted})
    return strict.render_as_string(hide_password=False)
