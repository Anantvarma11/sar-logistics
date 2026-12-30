"""Checks that compare rows with each other, and questions about values that were kept."""

import re
from collections import defaultdict

from app.ingestion.read import Table
from app.normalization.jobs import CleanFile, Job, paise_text
from app.validation.rules import Issue

GP_TOLERANCE_PAISE = 100  # 1 rupee


def run_checks(table: Table, mapping: dict[str, str], clean: CleanFile) -> None:
    """Set each row's final status and add the remaining issues."""
    clean.issues += exclude_exact_duplicates(table, clean.jobs)
    clean.issues += hold_conflicting_jobs(clean.jobs)
    has_supplied_gp = "gp_supplied" in mapping
    for job in clean.jobs:
        clean.issues += check_job(job, has_supplied_gp)
    clean.issues += find_shared_cities(clean.jobs)
    clean.issues += find_sequence_gaps(clean.jobs)


def exclude_exact_duplicates(table: Table, jobs: list[Job]) -> list[Issue]:
    """Compare the original cells, so only a true copy counts. The first one is kept."""
    first_seen: dict[tuple, int] = {}
    issues = []
    for row, job in zip(table.rows, jobs, strict=True):
        key = tuple((cell["t"], cell["v"]) for cell in row.cells.values())
        original = first_seen.setdefault(key, row.number)
        if original != row.number:
            job.row_status = "excluded"
            issues.append(
                Issue(
                    "R01",
                    row.number,
                    "job_no",
                    job.job_no,
                    reason=f"Every column matches row {original}, which is kept.",
                    details={"kept_row": original},
                )
            )
    return issues


def hold_conflicting_jobs(jobs: list[Job]) -> list[Issue]:
    copies: dict[str, list[Job]] = defaultdict(list)
    for job in jobs:
        if job.job_no and job.row_status != "excluded":
            copies[job.job_no].append(job)
    issues = []
    for job_no, versions in copies.items():
        if len(versions) == 1:
            continue
        rows = [job.row_number for job in versions]
        for job in versions:
            job.row_status = "held"
            issues.append(Issue("R13", job.row_number, "job_no", job_no, details={"rows": rows}))
    return issues


def check_job(job: Job, has_supplied_gp: bool) -> list[Issue]:
    row = job.row_number
    issues = []
    if job.salesperson is None:
        issues.append(Issue("R07", row, "salesperson"))
    if job.customer is None:
        issues.append(Issue("R08", row, "customer"))
    if has_supplied_gp and job.gp_paise is not None:
        calculated = paise_text(job.gp_paise)
        if job.gp_supplied_paise is None:
            issues.append(Issue("R06", row, "gp_supplied", None, calculated))
        elif abs(job.gp_supplied_paise - job.gp_paise) > GP_TOLERANCE_PAISE:
            supplied = paise_text(job.gp_supplied_paise)
            issues.append(Issue("R14", row, "gp_supplied", supplied, calculated))
    if wrong := wrong_port_codes(job):
        value = job.trade_lane or job.origin or job.destination
        issues.append(Issue("R09", row, "trade_lane", value, details={"codes": wrong}))
    if (job.shipment_type or "").upper() == "LCL" and job.containers and job.containers > 1:
        issues.append(Issue("R10", row, "containers", f"{job.containers:f}"))
    if job.invoice_date and job.payment_date and job.payment_date < job.invoice_date:
        issues.append(
            Issue(
                "R16",
                row,
                "payment_date",
                job.payment_date.isoformat(),
                details={"invoice_date": job.invoice_date.isoformat()},
            )
        )
    return issues


def wrong_port_codes(job: Job) -> list[str]:
    if job.origin or job.destination:
        # These columns hold port or airport codes: five letters or three.
        codes, valid = [c for c in (job.origin, job.destination) if c], r"[A-Za-z]{5}|[A-Za-z]{3}"
    else:
        codes, valid = re.split(r"\s*-\s*", job.trade_lane or ""), r"[A-Za-z]{5}"
    return [code for code in codes if code and not re.fullmatch(valid, code)]


def find_shared_cities(jobs: list[Job]) -> list[Issue]:
    codes: dict[str, set[str]] = defaultdict(set)
    for job in jobs:
        if job.city and job.zone_code:
            codes[job.city].add(job.zone_code)
    return [
        Issue(
            "R11",
            None,
            "zone",
            city,
            reason=f"{city} appears under {len(found)} zone codes: {', '.join(sorted(found))}.",
            details={"city": city, "zone_codes": sorted(found)},
        )
        for city, found in sorted(codes.items())
        if len(found) > 1
    ]


def find_sequence_gaps(jobs: list[Job]) -> list[Issue]:
    """Report missing numbers only when job numbers clearly run in sequence: at most one number
    missing for every ten present. Otherwise the numbering has gaps by design."""
    series: dict[tuple[str, int], dict[int, Job]] = defaultdict(dict)
    for job in jobs:
        if match := re.fullmatch(r"(.*?)(\d+)", job.job_no or ""):
            series[match[1], len(match[2])][int(match[2])] = job
    duplicate_rows = {job.row_number: job for job in jobs if job.row_status == "excluded"}
    issues = []
    for (prefix, digits), found in series.items():
        numbers = sorted(found)
        span = numbers[-1] - numbers[0] + 1
        if span == len(numbers) or (span - len(numbers)) * 10 > len(numbers):
            continue
        for number in range(numbers[0], numbers[-1]):
            if number in found:
                continue
            missing = f"{prefix}{number:0{digits}}"
            before = found.get(number - 1)
            # `found` holds the last row with the previous number: a duplicate, if there is one.
            in_its_place = bool(before and before.row_number in duplicate_rows)
            reason = f"{missing} is not in the file."
            if in_its_place:
                reason += " A duplicate row sits in its position, so the job may be overwritten."
            details = {"missing_job_no": missing, "duplicate_in_its_place": in_its_place}
            issues.append(Issue("R12", None, "job_no", missing, reason=reason, details=details))
    return issues
