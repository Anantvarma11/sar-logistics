"""Access reviews: someone checks who has what, and removes what is no longer needed.

A review copies the access that exists when it is made. Nothing changes until it is completed.
Then every removal goes through the same functions as the Users and Project Access pages, so the
same rules apply, and all of them are saved together.
"""

import uuid
from collections import Counter
from collections.abc import Collection
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.access.checks import permissions_of
from app.access.permissions import PERMISSIONS
from app.access.review_schemas import (
    Outcome,
    ReviewDetail,
    ReviewForm,
    ReviewItemOut,
    ReviewList,
    ReviewRow,
)
from app.access.rules import check_not_self, lock_access, refusal
from app.access.users import change_roles, get_user, roles_of
from app.audit import record
from app.core.errors import AppError
from app.core.spreadsheet import to_csv
from app.models import (
    AccessReview,
    AccessReviewItem,
    Project,
    ProjectAccess,
    Role,
    Team,
    TeamMember,
    User,
    UserRole,
)
from app.org.projects import can_open, take_access

RESULT_WORDS = {
    "kept": "Kept",
    "removed": "Removed",
    "already_gone": "Already gone",
    "blocked": "Blocked",
    None: "Not reviewed",
}


def about(review: AccessReview) -> tuple[str, uuid.UUID, str]:
    return ("access_review", review.id, review.name)


def create_review(db: Session, actor: User, form: ReviewForm, now: datetime) -> AccessReview:
    lock_access(db)  # so the copy can't be half before and half after a change
    scope = {"kind": form.scope}
    if form.scope != "everyone":
        target = db.get(Role if form.scope == "role" else Project, form.target_id)
        if target is None:
            raise AppError(422, "unknown_target", "This role or project doesn't exist any more.")
        scope |= {"id": str(target.id), "name": target.name}
    review = AccessReview(
        id=uuid.uuid4(),
        name=form.name,
        scope=scope,
        due_date=form.due_date,
        status="open",
        created_by_user_id=actor.id,
        created_at=now,
    )
    db.add(review)
    db.flush()
    items = []
    if form.scope != "project":
        items += copy_roles(db, form.target_id)
    if form.scope != "role":
        items += copy_projects(db, form.target_id)
    if not items:
        raise AppError(422, "nothing_to_review", "Nobody active has this access.")
    for item in items:
        item.review_id = review.id
    db.add_all(items)
    record(db, actor, "review.created", about(review), now, {"items": len(items)})
    db.commit()
    return review


def copy_roles(db: Session, only: uuid.UUID | None) -> list[AccessReviewItem]:
    query = (
        select(User, Role)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(User.is_active)
    )
    if only:
        query = query.where(Role.id == only)
    return [
        AccessReviewItem(
            user_id=user.id,
            last_sign_in_at=user.last_sign_in_at,
            kind="role",
            role_id=role.id,
            target_name=role.name,
        )
        for user, role in db.execute(query)
    ]


def copy_projects(db: Session, only: uuid.UUID | None) -> list[AccessReviewItem]:
    """One line for each person and project, however many ways they have it."""
    projects = select(Project).where(Project.is_active)
    if only:
        projects = projects.where(Project.id == only)
    items = []
    for project in db.scalars(projects).all():
        for user in db.scalars(select(User).where(User.is_active)).all():
            teams = teams_that_give(db, user.id, project.id)
            if teams or direct_access(db, user.id, project.id):
                items.append(
                    AccessReviewItem(
                        user_id=user.id,
                        last_sign_in_at=user.last_sign_in_at,
                        kind="project",
                        project_id=project.id,
                        target_name=project.name,
                        through_teams=", ".join(teams) or None,
                    )
                )
    return items


def direct_access(db: Session, user_id: uuid.UUID, project_id: uuid.UUID) -> ProjectAccess | None:
    return db.scalar(
        select(ProjectAccess).where(
            ProjectAccess.user_id == user_id, ProjectAccess.project_id == project_id
        )
    )


def teams_that_give(db: Session, user_id: uuid.UUID, project_id: uuid.UUID) -> list[str]:
    return list(
        db.scalars(
            select(Team.name)
            .join(TeamMember, TeamMember.team_id == Team.id)
            .join(ProjectAccess, ProjectAccess.team_id == Team.id)
            .where(
                TeamMember.user_id == user_id,
                ProjectAccess.project_id == project_id,
                Team.is_active,
            )
            .order_by(Team.name)
        )
    )


def find_review(db: Session, review_id: uuid.UUID, *, to_change: bool = False) -> AccessReview:
    """`to_change` makes simultaneous changes to one review wait their turn."""
    review = db.get(AccessReview, review_id, populate_existing=True, with_for_update=to_change)
    if review is None:
        raise AppError(404, "review_not_found", "This review doesn't exist.")
    if to_change and review.status != "open":
        raise AppError(409, "review_closed", f"This review is already {review.status}.")
    return review


def lines_of(db: Session, review_id: uuid.UUID) -> list[tuple[AccessReviewItem, User]]:
    query = (
        select(AccessReviewItem, User)
        .join(User, User.id == AccessReviewItem.user_id)
        .where(AccessReviewItem.review_id == review_id)
        .order_by(
            func.lower(User.display_name),
            User.username,
            AccessReviewItem.kind.desc(),
            AccessReviewItem.target_name,
        )
    )
    return [(item, user) for item, user in db.execute(query)]


def decide(
    db: Session,
    actor: User,
    review_id: uuid.UUID,
    item_id: uuid.UUID,
    decision: str,
    note: str | None,
    now: datetime,
) -> None:
    find_review(db, review_id, to_change=True)
    item = db.get(AccessReviewItem, item_id, populate_existing=True)
    if item is None or item.review_id != review_id:
        raise AppError(404, "item_not_found", "This line doesn't exist.")
    check_not_self(actor, item.user_id, "review your own access")
    item.decision, item.note = decision, note
    item.decided_by_user_id, item.decided_at = actor.id, now
    db.commit()


def cancel_review(db: Session, actor: User, review_id: uuid.UUID, now: datetime) -> None:
    review = find_review(db, review_id, to_change=True)
    review.status = "cancelled"
    record(db, actor, "review.cancelled", about(review), now)
    db.commit()


def apply(db: Session, actor: User, review_id: uuid.UUID, now: datetime) -> list[AccessReviewItem]:
    """Carries out every decision. The caller commits, or rolls back for a preview."""
    lock_access(db)
    find_review(db, review_id, to_change=True)
    items = [item for item, _ in lines_of(db, review_id)]
    if any(item.decision is None and item.user_id != actor.id for item in items):
        raise AppError(409, "undecided", "Decide every line first.")
    for item in items:
        if item.decision:
            try:
                with db.begin_nested():  # a refused removal undoes only itself
                    item.result, item.result_reason = carry_out(db, actor, item, now)
            except AppError as problem:
                item.result, item.result_reason = "blocked", problem.message
    db.flush()
    return items


def carry_out(
    db: Session, actor: User, item: AccessReviewItem, now: datetime
) -> tuple[str, str | None]:
    user = get_user(db, item.user_id)
    held = roles_of(db, user.id)
    direct = direct_access(db, user.id, item.project_id) if item.project_id else None
    teams = teams_that_give(db, user.id, item.project_id) if item.project_id else []
    if item.kind == "role":
        still_there = item.role_id in {role.id for role in held}
    else:
        still_there = bool(direct or teams)
    if not still_there:
        return "already_gone", None
    if item.decision == "keep":
        return "kept", None

    check_not_self(actor, user.id, "remove your own access")
    needed = "users.manage" if item.kind == "role" else "projects.manage"
    if needed not in permissions_of(db, actor.id):
        raise refusal(f"Removing this also needs this permission: {PERMISSIONS[needed].label}.")
    if item.kind == "role":
        change_roles(db, actor, user, [r.id for r in held if r.id != item.role_id], now)
        return "removed", None
    if direct is None:
        raise refusal(f"This comes from a team ({', '.join(teams)}). Change it under Teams.")
    take_access(db, actor, db.get_one(Project, item.project_id), direct, now)
    db.flush()
    if can_open(db, user.id, item.project_id):
        return "removed", f"They can still open it through a team ({', '.join(teams)})."
    return "removed", None


def preview(db: Session, actor: User, review_id: uuid.UUID, now: datetime) -> list[Outcome]:
    """Exactly what completing would do, found by doing it and then undoing it."""
    items = apply(db, actor, review_id, now)
    names = dict(db.execute(select(User.id, User.display_name)).all())
    outcomes = [
        Outcome(
            item_id=item.id,
            user_name=names[item.user_id],
            target_name=item.target_name,
            kind=item.kind,
            result=item.result,
            reason=item.result_reason,
        )
        for item in items
        if item.result != "kept"
    ]
    db.rollback()
    return outcomes


def complete(
    db: Session,
    actor: User,
    review_id: uuid.UUID,
    confirmed: Collection[uuid.UUID],
    now: datetime,
) -> None:
    items = apply(db, actor, review_id, now)
    if {item.id for item in items if item.result == "removed"} != set(confirmed):
        db.rollback()
        message = "Something changed since you saw the list. Look at it again."
        raise AppError(409, "review_changed", message)
    review = find_review(db, review_id, to_change=True)
    review.status, review.completed_at = "completed", now
    counts = Counter(item.result or "not_reviewed" for item in items)
    record(db, actor, "review.completed", about(review), now, dict(counts))
    db.commit()


def as_row(review: AccessReview, creator: str, total: int, decided: int) -> ReviewRow:
    return ReviewRow(
        id=review.id,
        name=review.name,
        scope=review.scope["kind"],
        scope_name=review.scope.get("name"),
        due_date=review.due_date,
        status=review.status,
        created_by=creator,
        created_at=review.created_at,
        completed_at=review.completed_at,
        items=total,
        decided=decided,
    )


def list_reviews(db: Session) -> ReviewList:
    query = (
        select(
            AccessReview,
            User.display_name,
            func.count(AccessReviewItem.id),
            func.count(AccessReviewItem.decision),
        )
        .join(User, User.id == AccessReview.created_by_user_id)
        .join(AccessReviewItem, AccessReviewItem.review_id == AccessReview.id)
        .group_by(AccessReview.id, User.display_name)
        .order_by(AccessReview.created_at.desc())
    )
    projects = select(Project).where(Project.is_active).order_by(Project.name)
    return ReviewList(
        reviews=[as_row(*found) for found in db.execute(query)],
        roles=[{"id": r.id, "name": r.name} for r in db.scalars(select(Role).order_by(Role.name))],
        projects=[{"id": p.id, "name": p.name} for p in db.scalars(projects)],
    )


def get_detail(
    db: Session, viewer: User, held: Collection[str], review_id: uuid.UUID
) -> ReviewDetail:
    review = find_review(db, review_id)
    names = dict(db.execute(select(User.id, User.display_name)).all())
    copied = [
        "id", "last_sign_in_at", "kind", "target_name", "through_teams", "decision", "note",
        "decided_at", "result", "result_reason",
    ]  # fmt: skip
    items = [
        ReviewItemOut(
            **{name: getattr(item, name) for name in copied},
            user_name=user.display_name,
            username=user.username,
            is_sample=user.is_sample,
            is_shared=user.is_shared,
            is_mine=user.id == viewer.id,
            decided_by=names.get(item.decided_by_user_id),
        )
        for item, user in lines_of(db, review_id)
    ]
    creator = names[review.created_by_user_id]
    decided = sum(item.decision is not None for item in items)
    can_change = review.status == "open" and "reviews.manage" in held
    return ReviewDetail(
        **vars(as_row(review, creator, len(items), decided)),
        lines=items,
        can_change=can_change,
        # The reviewer's own lines wait for someone else, but they don't hold up the review.
        can_complete=can_change and all(item.decision or item.is_mine for item in items),
    )


def report(detail: ReviewDetail) -> str:
    if detail.status != "completed":
        raise AppError(409, "review_not_completed", "The report exists once a review is completed.")
    headings = [
        "Name", "Username", "Kind", "Role or project", "Through team", "Last sign-in (UTC)",
        "Decision", "Note", "Decided by", "Decided at (UTC)", "Result", "Reason",
    ]  # fmt: skip

    def moment(value: datetime | None) -> str:
        return value.strftime("%Y-%m-%d %H:%M") if value else ""

    return to_csv(
        headings,
        [
            [
                line.user_name, line.username, line.kind, line.target_name, line.through_teams,
                moment(line.last_sign_in_at) or "Never", line.decision, line.note,
                line.decided_by, moment(line.decided_at), RESULT_WORDS[line.result],
                line.result_reason,
            ]
            for line in detail.lines
        ],
    )  # fmt: skip
