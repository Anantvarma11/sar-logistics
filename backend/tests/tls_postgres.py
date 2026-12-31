"""A throwaway Postgres with TLS, for tests that need a real certificate check.

Its certificate comes from an authority made for the test, which nothing else trusts. It uses the
Postgres image from docker-compose.yml, never downloads one, and only this computer can reach it.
"""

import os
import secrets
import shutil
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import psycopg
import pytest

IMAGE = "postgres:16"
# The key must belong to the database's own user, which a shared folder can't arrange.
START = """
install -d -o postgres /certs && install -o postgres -m 600 /tls/server.key /tls/server.pem /certs
exec docker-entrypoint.sh postgres -c ssl=on \
  -c ssl_cert_file=/certs/server.pem -c ssl_key_file=/certs/server.key
"""


@dataclass(frozen=True)
class TlsPostgres:
    port: int
    password: str = field(repr=False)
    authority: str  # the file with the certificate that signed the server's

    def address(self, database: str = "postgres", host: str = "localhost", query: str = "") -> str:
        """The certificate names "localhost", so "127.0.0.1" is the same server by a wrong name."""
        login = f"postgres:{self.password}"
        return f"postgresql://{login}@{host}:{self.port}/{database}{query}"

    def run(self, statement: str, database: str = "postgres") -> None:
        """Prepares something, over an ordinary connection."""
        address = self.address(database, query="?sslmode=require")
        with psycopg.connect(address, autocommit=True) as connection:
            connection.execute(statement)


def run(*command: str, **options) -> str:
    done = subprocess.run(command, capture_output=True, text=True, check=True, **options)
    return done.stdout.strip()


def make_certificates(folder: Path) -> None:
    key = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes"]
    run("openssl", "req", "-x509", *key, "-keyout", "ca.key", "-out", "ca.pem", "-days", "2",
        "-subj", "/CN=Throwaway test authority", cwd=folder)  # fmt: skip
    run("openssl", "req", *key, "-keyout", "server.key", "-out", "server.csr",
        "-subj", "/CN=localhost", cwd=folder)  # fmt: skip
    (folder / "names").write_text("subjectAltName=DNS:localhost")
    run("openssl", "x509", "-req", "-in", "server.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
        "-CAcreateserial", "-days", "2", "-extfile", "names", "-out", "server.pem",
        cwd=folder)  # fmt: skip


@contextmanager
def tls_postgres(folder: Path) -> Iterator[TlsPostgres]:
    for tool in ("docker", "openssl"):
        if not shutil.which(tool):
            pytest.skip(f"needs {tool}")
    if subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True).returncode:
        pytest.skip(f"needs the local Docker image {IMAGE}")
    make_certificates(folder)
    password = secrets.token_urlsafe(18)
    name = f"sar-tls-test-{secrets.token_hex(4)}"
    run("docker", "run", "--pull=never", "--rm", "--detach", "--name", name,
        "--publish", "127.0.0.1::5432", "--volume", f"{folder}:/tls:ro",
        "--tmpfs", "/var/lib/postgresql/data", "--env", "POSTGRES_PASSWORD",
        IMAGE, "bash", "-c", START,
        env={**os.environ, "POSTGRES_PASSWORD": password})  # fmt: skip
    try:
        port = int(run("docker", "port", name, "5432/tcp").splitlines()[0].rpartition(":")[2])
        server = TlsPostgres(port, password, str(folder / "ca.pem"))
        for _ in range(120):
            try:
                server.run("select 1")
                break
            except psycopg.OperationalError:
                time.sleep(0.25)
        yield server
    finally:
        subprocess.run(["docker", "rm", "--force", name], capture_output=True)
