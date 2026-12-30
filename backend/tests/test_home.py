"""Home must show the same figures as the pages it links to."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.test_crm import add
from tests.test_dashboard import EVERY_FILE
from tests.test_data_hub import upload
from tests.test_pipeline import load


@EVERY_FILE
def test_home_agrees_with_every_page(signed_in: TestClient, db: Session, path: Path) -> None:
    batch_id = load(db, path).batch.id
    signed_in.post("/api/enquiries/samples")
    home = signed_in.get("/api/home").json()
    dashboard = signed_in.get("/api/dashboard", params={"batch_id": batch_id}).json()
    dataset = home["dataset"]
    assert dataset["batch"] == signed_in.get(f"/api/batches/{batch_id}").json()
    assert dataset["kpis"] == dashboard["kpis"]
    assert dataset["exceptions"] == dashboard["exceptions"]
    corrections = signed_in.get(f"/api/batches/{batch_id}/corrections").json()
    assert dataset["corrections"] == corrections["count"]
    assert home["crm"] == signed_in.get("/api/enquiries").json()["counts"]


def test_home_before_anything_is_loaded(signed_in: TestClient) -> None:
    home = signed_in.get("/api/home").json()
    assert home["dataset"] is None
    assert home["crm"] == {
        "total": 0,
        "samples": 0,
        "follow_ups": {"overdue": 0, "today": 0, "upcoming": 0},
        "stages": {"New": 0, "Quoted": 0, "Won": 0, "Lost": 0},
    }


@pytest.mark.parametrize("has_shared", [True, False])
def test_an_upload_never_replaces_the_shared_dataset_on_home(
    signed_in: TestClient, db: Session, has_shared: bool
) -> None:
    from tests.test_pipeline import WORKBOOK

    shared = load(db, WORKBOOK).batch.id if has_shared else None
    assert upload(signed_in).status_code == 201
    add(signed_in)
    home = signed_in.get("/api/home").json()
    assert home["crm"]["total"] == 1
    assert (home["dataset"] and home["dataset"]["batch"]["id"]) == (str(shared) if shared else None)
