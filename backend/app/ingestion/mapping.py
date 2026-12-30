"""Which column feeds which standard field. A new layout is configuration here, not new code."""

import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.core.errors import AppError


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    required: bool
    headings: tuple[str, ...]  # accepted headings, compared after simplify()


FIELDS = (
    Field("job_no", "Job number", True, ("shipment id", "job no", "job number")),
    Field("job_date", "Job date", True, ("shipment date", "booking date")),
    Field("zone", "Zone", True, ("zone",)),
    Field("salesperson", "Salesperson", True, ("sales rep", "salesperson")),
    Field("customer", "Customer", True, ("customer name", "customer")),
    Field("revenue", "Revenue", True, ("revenue", "revenue inr")),
    Field("cost", "Cost", True, ("cost", "cost inr")),
    Field("gp_supplied", "Gross profit", False, ("gp", "gp inr", "gross profit")),
    Field("trade_lane", "Trade lane", False, ("tradelane", "trade lane")),
    Field("shipment_type", "Shipment type", False, ("shipment type",)),
    Field("containers", "Containers", False, ("containers",)),
    Field("branch", "Branch", False, ("branch",)),
    Field("mode", "Mode", False, ("mode",)),
    Field("direction", "Direction", False, ("direction",)),
    Field("origin", "Origin", False, ("origin",)),
    Field("destination", "Destination", False, ("destination",)),
    Field("currency", "Currency", False, ("currency",)),
    Field("invoice_date", "Invoice date", False, ("invoice date",)),
    Field("payment_date", "Payment date", False, ("payment date",)),
    Field("status", "Status", False, ("status",)),
)
FIELD_BY_NAME = {field.name: field for field in FIELDS}

# Only used to recognise a currency that is named. No exchange rate is ever applied.
CURRENCY_CODES = frozenset(
    "INR USD EUR GBP AED SGD CNY JPY HKD AUD CAD CHF SAR QAR OMR KWD BHD THB MYR BDT LKR".split()
)


def simplify(heading: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", heading.lower()).strip()


def suggest_mapping(headings: Sequence[str]) -> dict[str, str]:
    """Match each field to the first unused heading it accepts."""
    mapping: dict[str, str] = {}
    for field in FIELDS:
        for heading in headings:
            if simplify(heading) in field.headings and heading not in mapping.values():
                mapping[field.name] = heading
                break
    return mapping


def check_mapping(mapping: dict[str, str], headings: Sequence[str]) -> None:
    unknown = sorted(set(mapping) - set(FIELD_BY_NAME))
    if unknown:
        raise AppError(422, "unknown_field", f"{unknown[0]} is not a field.", {"fields": unknown})
    missing = [f for f in FIELDS if f.required and f.name not in mapping]
    if missing:
        labels = ", ".join(f.label for f in missing)
        raise AppError(
            422,
            "missing_required_field",
            f"Map a column to {labels}.",
            {"fields": [f.name for f in missing]},
        )
    for name, heading in mapping.items():
        label = FIELD_BY_NAME[name].label
        if heading not in headings:
            raise AppError(
                422, "unknown_column", f"The file has no column for {label}.", {"field": name}
            )
        if list(mapping.values()).count(heading) > 1:
            raise AppError(
                422,
                "column_used_twice",
                f'The column "{heading}" is mapped to more than one field.',
                {"fields": [n for n, h in mapping.items() if h == heading]},
            )


def heading_currency(mapping: dict[str, str]) -> str | None:
    """The currency named by both amount headings, such as "Revenue (INR)", or None."""
    named = [
        CURRENCY_CODES & set(simplify(mapping[field]).upper().split())
        for field in ("revenue", "cost")
        if field in mapping
    ]
    shared = frozenset.intersection(*named) if named else frozenset()
    return next(iter(shared)) if len(shared) == 1 else None


def suggest_date_basis(mapping: dict[str, str]) -> str | None:
    """What the job date means, when the heading says so."""
    words = simplify(mapping.get("job_date", "")).split()
    if "booking" in words:
        return "booking_date"
    return "shipment_date" if "shipment" in words else None


def available_fields(mapping: dict[str, str]) -> list[str]:
    """Optional fields this file can answer questions about."""
    names = {name for name in mapping if not FIELD_BY_NAME[name].required}
    if {"origin", "destination"} <= names:
        names.add("trade_lane")  # built from the two ports
    return sorted(names)


def hash_choices(mapping: dict[str, str], sheet: str | None, date_basis: str) -> str:
    """Identifies everything the user chose, so the same choices on the same file are recognised."""
    choices = {"mapping": mapping, "sheet": sheet, "date_basis": date_basis}
    return hashlib.sha256(json.dumps(choices, sort_keys=True).encode()).hexdigest()
