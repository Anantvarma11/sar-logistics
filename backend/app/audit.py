"""The audit history. An event is saved in the same transaction as the change it describes."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import current_request_id
from app.models import AuditEvent, User

COMMAND_LINE = "Command line"
NOT_SIGNED_IN = "Not signed in"


def record(
    db: Session,
    actor: User | None,
    action: str,
    target: tuple[str, uuid.UUID | None, str],
    now: datetime,
    details: dict[str, Any] | None = None,
    actor_label: str = COMMAND_LINE,
) -> None:
    """Add one event. The caller commits it together with the change.

    `target` is its type, ID and label. Never pass a password, token, address, file name, customer
    or message: people who can read this history can't open other people's private records.
    """
    target_type, target_id, target_label = target
    db.add(
        AuditEvent(
            occurred_at=now,
            actor_user_id=actor.id if actor else None,
            actor_label=actor.display_name if actor else actor_label,
            action=action,
            target_type=target_type,
            target_id=target_id,
            target_label=target_label,
            details=details,
            request_id=current_request_id.get(),
        )
    )


def about_user(user: User) -> tuple[str, uuid.UUID, str]:
    return ("user", user.id, user.display_name)
