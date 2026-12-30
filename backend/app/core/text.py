"""Checks for text that people type. Postgres can't store some control characters."""

from pydantic import AfterValidator

UNSAVABLE = "This contains characters that can't be saved."


def clean_line(value: str) -> str:
    """One line of text without extra spaces."""
    value = " ".join(value.split())
    if not value:
        raise ValueError("This can't be empty.")
    if not value.isprintable():
        raise ValueError(UNSAVABLE)
    return value


def plain_email(value: str) -> str:
    """Only the shape is checked. The app never writes to this address."""
    value = clean_line(value)
    name, at, domain = value.rpartition("@")
    if not (name and at and "." in domain.strip(".")) or " " in value:
        raise ValueError("This doesn't look like an email address.")
    return value


def message_of(shortest: int) -> AfterValidator:
    """A few sentences. Line breaks are kept, and the page shows them as plain text."""

    def check(value: str) -> str:
        value = "\n".join(" ".join(line.split()) for line in value.strip().splitlines())
        if not value.replace("\n", "").isprintable():
            raise ValueError(UNSAVABLE)
        if len(value) < shortest:
            message = f"Write at least {shortest} characters."
            raise ValueError(message if shortest > 1 else "This can't be empty.")
        return value

    return AfterValidator(check)
