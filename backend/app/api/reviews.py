"""Settings: access reviews."""

import uuid

from fastapi import APIRouter, Response

from app.access import reviews
from app.access.checks import Permissions, require_permission
from app.access.review_schemas import (
    CompleteForm,
    DecisionForm,
    Outcome,
    ReviewDetail,
    ReviewForm,
    ReviewList,
)
from app.auth.dependencies import CurrentUser
from app.core.clock import Now
from app.core.database import Db

router = APIRouter(prefix="/access/reviews")
view = require_permission("access.view", "reviews.manage")
manage = require_permission("reviews.manage")


@router.get("", dependencies=[view])
def all_reviews(db: Db) -> ReviewList:
    return reviews.list_reviews(db)


@router.post("", status_code=201, dependencies=[manage])
def new_review(
    actor: CurrentUser, held: Permissions, db: Db, now: Now, form: ReviewForm
) -> ReviewDetail:
    review = reviews.create_review(db, actor, form, now)
    return reviews.get_detail(db, actor, held, review.id)


@router.get("/{review_id}", dependencies=[view])
def one_review(review_id: uuid.UUID, user: CurrentUser, held: Permissions, db: Db) -> ReviewDetail:
    return reviews.get_detail(db, user, held, review_id)


@router.put("/{review_id}/items/{item_id}", dependencies=[manage])
def decide(
    review_id: uuid.UUID,
    item_id: uuid.UUID,
    actor: CurrentUser,
    held: Permissions,
    db: Db,
    now: Now,
    form: DecisionForm,
) -> ReviewDetail:
    reviews.decide(db, actor, review_id, item_id, form.decision, form.note, now)
    return reviews.get_detail(db, actor, held, review_id)


@router.post("/{review_id}/preview", dependencies=[manage])
def preview(review_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now) -> list[Outcome]:
    return reviews.preview(db, actor, review_id, now)


@router.post("/{review_id}/complete", dependencies=[manage])
def complete(
    review_id: uuid.UUID,
    actor: CurrentUser,
    held: Permissions,
    db: Db,
    now: Now,
    form: CompleteForm,
) -> ReviewDetail:
    reviews.complete(db, actor, review_id, form.removals, now)
    return reviews.get_detail(db, actor, held, review_id)


@router.post("/{review_id}/cancel", status_code=204, dependencies=[manage])
def cancel(review_id: uuid.UUID, actor: CurrentUser, db: Db, now: Now) -> None:
    reviews.cancel_review(db, actor, review_id, now)


@router.get("/{review_id}/report.csv", response_class=Response, dependencies=[view])
def report(review_id: uuid.UUID, user: CurrentUser, held: Permissions, db: Db) -> Response:
    content = reviews.report(reviews.get_detail(db, user, held, review_id))
    return Response(
        content.encode(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="access-review.csv"'},
    )
