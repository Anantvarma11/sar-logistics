"""Fictional enquiries for trying the page, dated around today so that each list has something."""

import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.audit import record
from app.core.clock import india_date
from app.crm.service import record_event
from app.models import Enquiry, User

# customer, mode, origin, destination, volume, unit, days from today, stages so far
SAMPLES = (
    ("Sample Textiles", "Sea", "Kochi", "Hamburg", "2", "containers", -3, ("New",)),
    ("Sample Ceramics", "Sea", "Kandla", "Durban", "18.5", "tonnes", -1, ("New", "Quoted")),
    ("Sample Electronics", "Air", "Hyderabad", "Frankfurt", "640", "kg", 0, ("New",)),
    ("Sample Spices", "Sea", "Kochi", "Rotterdam", "24", "CBM", 4, ("New", "Quoted")),
    ("Sample Toys", "Air", "Pune", "Dubai", "310.25", "kg", 9, ("New",)),
    ("Sample Lamps", "Sea", "Kandla", "Jebel Ali", "3", "containers", -6, ("New", "Quoted", "Won")),
    ("Sample Paper", "Sea", "Kochi", "Colombo", "12", "tonnes", 2, ("New", "Quoted", "Lost")),
)  # fmt: skip


def add_samples(db: Session, user: User, now: datetime) -> int:
    """Each sample has a fixed ID for each user, so adding them again changes nothing."""
    added = 0
    for customer, mode, origin, destination, volume, unit, days, stages in SAMPLES:
        sample_id = uuid.uuid5(user.id, customer)
        inserted = db.scalar(
            insert(Enquiry)
            .values(
                id=sample_id,
                created_by_user_id=user.id,
                customer=customer,
                contact="contact@example.com",
                mode=mode,
                origin=origin,
                destination=destination,
                expected_volume=Decimal(volume),
                volume_unit=unit,
                follow_up_date=india_date(now) + timedelta(days=days),
                owner_name="Sample Owner",
                stage=stages[-1],
                is_sample=True,
                created_at=now,
                updated_at=now,
            )
            .on_conflict_do_nothing(index_elements=["id"])
            .returning(Enquiry.id)
        )
        if inserted is None:
            continue
        added += 1
        for step, (old, new) in enumerate(zip((None, *stages), stages, strict=False)):
            record_event(db, user, sample_id, old, new, now + timedelta(microseconds=step))
    if added:
        target = ("enquiry", None, "Sample enquiries")
        record(db, user, "enquiry.samples_added", target, now, {"count": added})
    db.commit()
    return added
