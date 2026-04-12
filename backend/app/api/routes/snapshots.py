from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlmodel import SQLModel, col, func, select

from app.api.deps import CurrentUser, SessionDep
from app.models import (
    Project,
    ScanRun,
    Snapshot,
    SnapshotPublic,
    SnapshotsPublic,
)

router = APIRouter(tags=["snapshots"])


class SnapshotCreateBody(SQLModel):
    """Request body for creating a snapshot."""

    name: str
    scan_run_id: uuid.UUID


@router.post("/projects/{project_id}/snapshots", response_model=SnapshotPublic)
def create_snapshot(
    *,
    session: SessionDep,
    current_user: CurrentUser,
    project_id: uuid.UUID,
    body: SnapshotCreateBody,
) -> Any:
    """Create a snapshot from a completed scan run."""
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not current_user.is_superuser and project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")

    scan_run = session.get(ScanRun, body.scan_run_id)
    if not scan_run:
        raise HTTPException(status_code=404, detail="Scan run not found")
    if scan_run.project_id != project_id:
        raise HTTPException(
            status_code=400, detail="Scan run does not belong to this project"
        )
    if scan_run.status != "completed":
        raise HTTPException(
            status_code=409,
            detail="Snapshot can only be created from a completed scan run",
        )

    snapshot = Snapshot(
        project_id=project_id,
        scan_run_id=body.scan_run_id,
        name=body.name,
        created_by=current_user.id,
    )
    session.add(snapshot)
    session.commit()
    session.refresh(snapshot)
    return snapshot


@router.get("/projects/{project_id}/snapshots", response_model=SnapshotsPublic)
def list_snapshots(
    session: SessionDep,
    current_user: CurrentUser,
    project_id: uuid.UUID,
    skip: int = 0,
    limit: int = 50,
) -> Any:
    """List snapshots for a project."""
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not current_user.is_superuser and project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")

    count_statement = (
        select(func.count())
        .select_from(Snapshot)
        .where(Snapshot.project_id == project_id)
    )
    count = session.exec(count_statement).one()

    statement = (
        select(Snapshot)
        .where(Snapshot.project_id == project_id)
        .order_by(col(Snapshot.created_at).desc())
        .offset(skip)
        .limit(limit)
    )
    snapshots = session.exec(statement).all()
    data = [SnapshotPublic.model_validate(s) for s in snapshots]
    return SnapshotsPublic(data=data, count=count)
