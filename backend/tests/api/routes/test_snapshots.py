from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models import ScanRun, Snapshot
from tests.api.routes.test_projects import create_random_project
from tests.utils.utils import random_lower_string


def create_completed_scan(db: Session, project_id: uuid.UUID) -> ScanRun:
    """Create a scan run already in 'completed' state."""
    scan_run = ScanRun(project_id=project_id, status="completed")
    db.add(scan_run)
    db.commit()
    db.refresh(scan_run)
    return scan_run


def create_pending_scan(db: Session, project_id: uuid.UUID) -> ScanRun:
    """Create a scan run in 'pending' state."""
    scan_run = ScanRun(project_id=project_id, status="pending")
    db.add(scan_run)
    db.commit()
    db.refresh(scan_run)
    return scan_run


def create_snapshot_for_scan(
    db: Session,
    project_id: uuid.UUID,
    scan_run_id: uuid.UUID,
    created_by: uuid.UUID,
) -> Snapshot:
    snap = Snapshot(
        project_id=project_id,
        scan_run_id=scan_run_id,
        name=random_lower_string(),
        created_by=created_by,
    )
    db.add(snap)
    db.commit()
    db.refresh(snap)
    return snap


# ── Create snapshot ────────────────────────────────────────────────────────────

def test_create_snapshot(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    scan = create_completed_scan(db, project.id)

    response = client.post(
        f"{settings.API_V1_STR}/projects/{project.id}/snapshots",
        headers=superuser_token_headers,
        json={"name": "snap-1", "scan_run_id": str(scan.id)},
    )
    assert response.status_code == 200
    content = response.json()
    assert content["name"] == "snap-1"
    assert content["scan_run_id"] == str(scan.id)
    assert content["project_id"] == str(project.id)
    assert "id" in content


def test_create_snapshot_project_not_found(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    scan = create_completed_scan(db, project.id)

    response = client.post(
        f"{settings.API_V1_STR}/projects/{uuid.uuid4()}/snapshots",
        headers=superuser_token_headers,
        json={"name": "snap", "scan_run_id": str(scan.id)},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Project not found"


def test_create_snapshot_scan_not_found(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)

    response = client.post(
        f"{settings.API_V1_STR}/projects/{project.id}/snapshots",
        headers=superuser_token_headers,
        json={"name": "snap", "scan_run_id": str(uuid.uuid4())},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Scan run not found"


def test_create_snapshot_wrong_project(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    """Scan run belongs to a different project than the URL project_id."""
    project_a = create_random_project(db)
    project_b = create_random_project(db)
    scan = create_completed_scan(db, project_b.id)

    response = client.post(
        f"{settings.API_V1_STR}/projects/{project_a.id}/snapshots",
        headers=superuser_token_headers,
        json={"name": "snap", "scan_run_id": str(scan.id)},
    )
    assert response.status_code == 400
    assert "does not belong" in response.json()["detail"]


def test_create_snapshot_non_completed_scan(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    scan = create_pending_scan(db, project.id)

    response = client.post(
        f"{settings.API_V1_STR}/projects/{project.id}/snapshots",
        headers=superuser_token_headers,
        json={"name": "snap", "scan_run_id": str(scan.id)},
    )
    assert response.status_code == 409
    assert "completed" in response.json()["detail"]


def test_create_snapshot_not_enough_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    scan = create_completed_scan(db, project.id)

    response = client.post(
        f"{settings.API_V1_STR}/projects/{project.id}/snapshots",
        headers=normal_user_token_headers,
        json={"name": "snap", "scan_run_id": str(scan.id)},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Not enough permissions"


# ── List snapshots ─────────────────────────────────────────────────────────────

def test_list_snapshots(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    scan = create_completed_scan(db, project.id)
    # Create two snapshots via API
    for i in range(2):
        client.post(
            f"{settings.API_V1_STR}/projects/{project.id}/snapshots",
            headers=superuser_token_headers,
            json={"name": f"snap-{i}", "scan_run_id": str(scan.id)},
        )

    response = client.get(
        f"{settings.API_V1_STR}/projects/{project.id}/snapshots",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["count"] >= 2
    assert len(content["data"]) >= 2


def test_list_snapshots_project_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    response = client.get(
        f"{settings.API_V1_STR}/projects/{uuid.uuid4()}/snapshots",
        headers=superuser_token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Project not found"


def test_list_snapshots_not_enough_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)

    response = client.get(
        f"{settings.API_V1_STR}/projects/{project.id}/snapshots",
        headers=normal_user_token_headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Not enough permissions"
