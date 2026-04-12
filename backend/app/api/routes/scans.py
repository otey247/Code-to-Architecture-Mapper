from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlmodel import col, func, select

from app.api.deps import CurrentUser, SessionDep
from app.models import (
    ArchitectureEdge,
    ArchitectureNode,
    Project,
    ScanRun,
    ScanRunPublic,
    ScanRunsPublic,
    SmellFinding,
)
from app.scanner.mapper import build_architecture, build_placeholder_architecture
from app.scanner.python_scanner import scan_directory
from app.scanner.smell_detector import detect_smells

router = APIRouter(tags=["scans"])

# Base directory that local filesystem scans are restricted to.
# Defaults to the value of the SCAN_BASE_DIR env var; if not set, local
# filesystem scanning is disabled and a placeholder architecture is used.
_SCAN_BASE_DIR: str | None = os.environ.get("SCAN_BASE_DIR")


def _resolve_scan_path(repo_ref: str) -> str | None:
    """
    Validate and resolve ``repo_ref`` to a safe absolute path.

    Returns the resolved path string when scanning is allowed, or ``None``
    when the reference should fall back to the placeholder architecture.

    Raises ``HTTPException(400)`` if the path attempts to escape the allowed
    base directory (path-traversal attack).
    """
    if not repo_ref or not _SCAN_BASE_DIR:
        return None

    base = Path(_SCAN_BASE_DIR).resolve()
    try:
        target = (base / repo_ref).resolve()
    except (ValueError, OSError):
        return None

    # Reject any path that escapes the configured base directory
    try:
        target.relative_to(base)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=(
                "Repository reference is outside the allowed scan directory. "
                "Only paths within the configured base directory are permitted."
            ),
        )

    if not target.is_dir():
        return None

    return str(target)


def _run_scan(
    session: SessionDep,
    project: Project,
    scan_run: ScanRun,
) -> None:
    """
    Execute the scanner synchronously.  Catches all exceptions so the API
    never crashes — on failure the scan_run is marked as 'failed'.
    """
    try:
        scan_run.status = "running"
        scan_run.started_at = datetime.now(timezone.utc)
        session.add(scan_run)
        session.commit()
        session.refresh(scan_run)

        repo_ref = project.repo_reference or ""
        nodes: list[ArchitectureNode]
        edges: list[ArchitectureEdge]

        safe_path = _resolve_scan_path(repo_ref)
        if safe_path:
            scan_result = scan_directory(safe_path)
            nodes, edges = build_architecture(scan_result, scan_run.id)
        else:
            nodes, edges = build_placeholder_architecture(project.title, scan_run.id)

        if not nodes:
            nodes, edges = build_placeholder_architecture(project.title, scan_run.id)

        for node in nodes:
            session.add(node)
        session.commit()

        for edge in edges:
            session.add(edge)
        session.commit()

        findings: list[SmellFinding] = detect_smells(nodes, edges, scan_run.id)
        for finding in findings:
            session.add(finding)
        session.commit()

        scan_run.status = "completed"
        scan_run.completed_at = datetime.now(timezone.utc)
        session.add(scan_run)
        session.commit()
        session.refresh(scan_run)

    except Exception as exc:  # noqa: BLE001
        scan_run.status = "failed"
        scan_run.completed_at = datetime.now(timezone.utc)
        scan_run.error_summary = str(exc)[:2000]
        session.add(scan_run)
        session.commit()


@router.post("/projects/{project_id}/scans", response_model=ScanRunPublic)
def trigger_scan(
    *,
    session: SessionDep,
    current_user: CurrentUser,
    project_id: uuid.UUID,
) -> Any:
    """Trigger a new scan run for a project."""
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not current_user.is_superuser and project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")

    scan_run = ScanRun(project_id=project_id, status="pending")
    session.add(scan_run)
    session.commit()
    session.refresh(scan_run)

    _run_scan(session=session, project=project, scan_run=scan_run)

    session.refresh(scan_run)
    return scan_run


@router.get("/projects/{project_id}/scans", response_model=ScanRunsPublic)
def list_scans(
    session: SessionDep,
    current_user: CurrentUser,
    project_id: uuid.UUID,
    skip: int = 0,
    limit: int = 50,
) -> Any:
    """List all scan runs for a project."""
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not current_user.is_superuser and project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")

    count_statement = (
        select(func.count())
        .select_from(ScanRun)
        .where(ScanRun.project_id == project_id)
    )
    count = session.exec(count_statement).one()

    statement = (
        select(ScanRun)
        .where(ScanRun.project_id == project_id)
        .order_by(col(ScanRun.created_at).desc())
        .offset(skip)
        .limit(limit)
    )
    scan_runs = session.exec(statement).all()
    data = [ScanRunPublic.model_validate(s) for s in scan_runs]
    return ScanRunsPublic(data=data, count=count)


@router.get("/scans/{scan_id}", response_model=ScanRunPublic)
def get_scan(
    session: SessionDep,
    current_user: CurrentUser,
    scan_id: uuid.UUID,
) -> Any:
    """Get details of a scan run."""
    scan_run = session.get(ScanRun, scan_id)
    if not scan_run:
        raise HTTPException(status_code=404, detail="Scan run not found")

    project = session.get(Project, scan_run.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not current_user.is_superuser and project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")

    return scan_run


@router.get("/scans/{scan_id}/status")
def get_scan_status(
    session: SessionDep,
    current_user: CurrentUser,
    scan_id: uuid.UUID,
) -> Any:
    """Get the status of a scan run."""
    scan_run = session.get(ScanRun, scan_id)
    if not scan_run:
        raise HTTPException(status_code=404, detail="Scan run not found")

    project = session.get(Project, scan_run.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not current_user.is_superuser and project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")

    return {
        "scan_id": str(scan_run.id),
        "status": scan_run.status,
        "started_at": scan_run.started_at,
        "completed_at": scan_run.completed_at,
        "error_summary": scan_run.error_summary,
    }
