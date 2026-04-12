from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlmodel import select

from app.api.deps import CurrentUser, SessionDep
from app.models import (
    ArchitectureEdge,
    ArchitectureEdgePublic,
    ArchitectureNode,
    ArchitectureNodePublic,
    GraphData,
    Project,
    ScanRun,
    SmellFinding,
    SmellFindingPublic,
    SmellFindingsPublic,
)

router = APIRouter(tags=["analysis"])


def _assert_scan_access(
    session: SessionDep,
    current_user: Any,
    scan_id: uuid.UUID,
) -> ScanRun:
    scan_run = session.get(ScanRun, scan_id)
    if not scan_run:
        raise HTTPException(status_code=404, detail="Scan run not found")
    project = session.get(Project, scan_run.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not current_user.is_superuser and project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    return scan_run


@router.get("/scans/{scan_id}/graph", response_model=GraphData)
def get_graph(
    session: SessionDep,
    current_user: CurrentUser,
    scan_id: uuid.UUID,
) -> Any:
    """Return nodes and edges for a scan run."""
    _assert_scan_access(session, current_user, scan_id)

    nodes = session.exec(
        select(ArchitectureNode).where(ArchitectureNode.scan_run_id == scan_id)
    ).all()
    edges = session.exec(
        select(ArchitectureEdge).where(ArchitectureEdge.scan_run_id == scan_id)
    ).all()

    return GraphData(
        scan_run_id=scan_id,
        nodes=[ArchitectureNodePublic.model_validate(n) for n in nodes],
        edges=[ArchitectureEdgePublic.model_validate(e) for e in edges],
    )


@router.get("/scans/{scan_id}/components", response_model=list[ArchitectureNodePublic])
def get_components(
    session: SessionDep,
    current_user: CurrentUser,
    scan_id: uuid.UUID,
) -> Any:
    """Return all architecture nodes for a scan run."""
    _assert_scan_access(session, current_user, scan_id)

    nodes = session.exec(
        select(ArchitectureNode).where(ArchitectureNode.scan_run_id == scan_id)
    ).all()
    return [ArchitectureNodePublic.model_validate(n) for n in nodes]


@router.get("/scans/{scan_id}/smells", response_model=SmellFindingsPublic)
def get_smells(
    session: SessionDep,
    current_user: CurrentUser,
    scan_id: uuid.UUID,
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """Return smell findings for a scan run."""
    _assert_scan_access(session, current_user, scan_id)

    findings = session.exec(
        select(SmellFinding)
        .where(SmellFinding.scan_run_id == scan_id)
        .offset(skip)
        .limit(limit)
    ).all()

    from sqlmodel import func

    count = session.exec(
        select(func.count())
        .select_from(SmellFinding)
        .where(SmellFinding.scan_run_id == scan_id)
    ).one()

    return SmellFindingsPublic(
        data=[SmellFindingPublic.model_validate(f) for f in findings],
        count=count,
    )
