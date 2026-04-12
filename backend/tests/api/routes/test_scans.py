from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models import Project, ScanRun
from tests.api.routes.test_projects import create_random_project


def create_scan_for_project(db: Session, project: Project) -> ScanRun:
    scan_run = ScanRun(project_id=project.id, status="pending")
    db.add(scan_run)
    db.commit()
    db.refresh(scan_run)
    return scan_run


def test_trigger_scan(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    response = client.post(
        f"{settings.API_V1_STR}/projects/{project.id}/scans",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["project_id"] == str(project.id)
    assert content["status"] in ("completed", "failed", "running", "pending")
    assert "id" in content


def test_trigger_scan_project_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    response = client.post(
        f"{settings.API_V1_STR}/projects/{uuid.uuid4()}/scans",
        headers=superuser_token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Project not found"


def test_list_scans(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    create_scan_for_project(db, project)
    create_scan_for_project(db, project)
    response = client.get(
        f"{settings.API_V1_STR}/projects/{project.id}/scans",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["count"] >= 2
    assert len(content["data"]) >= 2


def test_get_scan(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    scan = create_scan_for_project(db, project)
    response = client.get(
        f"{settings.API_V1_STR}/scans/{scan.id}",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["id"] == str(scan.id)
    assert content["project_id"] == str(project.id)


def test_get_scan_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    response = client.get(
        f"{settings.API_V1_STR}/scans/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Scan run not found"


def test_get_scan_status(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    scan = create_scan_for_project(db, project)
    response = client.get(
        f"{settings.API_V1_STR}/scans/{scan.id}/status",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["scan_id"] == str(scan.id)
    assert "status" in content


def test_get_graph_data(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    response = client.post(
        f"{settings.API_V1_STR}/projects/{project.id}/scans",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    scan_id = response.json()["id"]

    response = client.get(
        f"{settings.API_V1_STR}/scans/{scan_id}/graph",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert "nodes" in content
    assert "edges" in content
    assert content["scan_run_id"] == scan_id


def test_get_graph_data_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    response = client.get(
        f"{settings.API_V1_STR}/scans/{uuid.uuid4()}/graph",
        headers=superuser_token_headers,
    )
    assert response.status_code == 404


def test_get_graph_data_not_enough_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    scan = create_scan_for_project(db, project)
    response = client.get(
        f"{settings.API_V1_STR}/scans/{scan.id}/graph",
        headers=normal_user_token_headers,
    )
    assert response.status_code == 403


def test_get_components(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    response = client.post(
        f"{settings.API_V1_STR}/projects/{project.id}/scans",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    scan_id = response.json()["id"]

    response = client.get(
        f"{settings.API_V1_STR}/scans/{scan_id}/components",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert isinstance(content, list)


def test_get_components_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    response = client.get(
        f"{settings.API_V1_STR}/scans/{uuid.uuid4()}/components",
        headers=superuser_token_headers,
    )
    assert response.status_code == 404


def test_get_components_not_enough_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    scan = create_scan_for_project(db, project)
    response = client.get(
        f"{settings.API_V1_STR}/scans/{scan.id}/components",
        headers=normal_user_token_headers,
    )
    assert response.status_code == 403


def test_get_smells(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    response = client.post(
        f"{settings.API_V1_STR}/projects/{project.id}/scans",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    scan_id = response.json()["id"]

    response = client.get(
        f"{settings.API_V1_STR}/scans/{scan_id}/smells",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert "data" in content
    assert "count" in content


def test_get_smells_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    response = client.get(
        f"{settings.API_V1_STR}/scans/{uuid.uuid4()}/smells",
        headers=superuser_token_headers,
    )
    assert response.status_code == 404


def test_get_smells_not_enough_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    project = create_random_project(db)
    scan = create_scan_for_project(db, project)
    response = client.get(
        f"{settings.API_V1_STR}/scans/{scan.id}/smells",
        headers=normal_user_token_headers,
    )
    assert response.status_code == 403
