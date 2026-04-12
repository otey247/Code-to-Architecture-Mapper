from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlmodel import Session, select

from app.core.security import get_password_hash, verify_password
from app.models import (
    ArchitectureEdge,
    ArchitectureNode,
    Item,
    ItemCreate,
    Project,
    ProjectCreate,
    ProjectUpdate,
    ScanRun,
    SmellFinding,
    Snapshot,
    User,
    UserCreate,
    UserUpdate,
)


def create_user(*, session: Session, user_create: UserCreate) -> User:
    db_obj = User.model_validate(
        user_create, update={"hashed_password": get_password_hash(user_create.password)}
    )
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_user(*, session: Session, db_user: User, user_in: UserUpdate) -> Any:
    user_data = user_in.model_dump(exclude_unset=True)
    extra_data = {}
    if "password" in user_data:
        password = user_data["password"]
        hashed_password = get_password_hash(password)
        extra_data["hashed_password"] = hashed_password
    db_user.sqlmodel_update(user_data, update=extra_data)
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


def get_user_by_email(*, session: Session, email: str) -> User | None:
    statement = select(User).where(User.email == email)
    session_user = session.exec(statement).first()
    return session_user


# Dummy hash to use for timing attack prevention when user is not found
# This is an Argon2 hash of a random password, used to ensure constant-time comparison
DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$MjQyZWE1MzBjYjJlZTI0Yw$YTU4NGM5ZTZmYjE2NzZlZjY0ZWY3ZGRkY2U2OWFjNjk"


def authenticate(*, session: Session, email: str, password: str) -> User | None:
    db_user = get_user_by_email(session=session, email=email)
    if not db_user:
        # Prevent timing attacks by running password verification even when user doesn't exist
        # This ensures the response time is similar whether or not the email exists
        verify_password(password, DUMMY_HASH)
        return None
    verified, updated_password_hash = verify_password(password, db_user.hashed_password)
    if not verified:
        return None
    if updated_password_hash:
        db_user.hashed_password = updated_password_hash
        session.add(db_user)
        session.commit()
        session.refresh(db_user)
    return db_user


def create_item(*, session: Session, item_in: ItemCreate, owner_id: uuid.UUID) -> Item:
    db_item = Item.model_validate(item_in, update={"owner_id": owner_id})
    session.add(db_item)
    session.commit()
    session.refresh(db_item)
    return db_item


# ---------------------------------------------------------------------------
# Project CRUD
# ---------------------------------------------------------------------------


def create_project(
    *, session: Session, project_in: ProjectCreate, owner_id: uuid.UUID
) -> Project:
    db_project = Project.model_validate(project_in, update={"owner_id": owner_id})
    session.add(db_project)
    session.commit()
    session.refresh(db_project)
    return db_project


def get_project(*, session: Session, project_id: uuid.UUID) -> Project | None:
    return session.get(Project, project_id)


def update_project(
    *, session: Session, db_project: Project, project_in: ProjectUpdate
) -> Project:
    update_data = project_in.model_dump(exclude_unset=True)
    update_data["updated_at"] = datetime.now(timezone.utc)
    db_project.sqlmodel_update(update_data)
    session.add(db_project)
    session.commit()
    session.refresh(db_project)
    return db_project


def delete_project(*, session: Session, db_project: Project) -> None:
    session.delete(db_project)
    session.commit()


# ---------------------------------------------------------------------------
# ScanRun CRUD
# ---------------------------------------------------------------------------


def create_scan_run(*, session: Session, project_id: uuid.UUID) -> ScanRun:
    db_scan = ScanRun(project_id=project_id, status="pending")
    session.add(db_scan)
    session.commit()
    session.refresh(db_scan)
    return db_scan


def get_scan_run(*, session: Session, scan_run_id: uuid.UUID) -> ScanRun | None:
    return session.get(ScanRun, scan_run_id)


def update_scan_run_status(
    *,
    session: Session,
    db_scan: ScanRun,
    status: str,
    started_at: datetime | None = None,
    completed_at: datetime | None = None,
    error_summary: str | None = None,
) -> ScanRun:
    db_scan.status = status
    if started_at is not None:
        db_scan.started_at = started_at
    if completed_at is not None:
        db_scan.completed_at = completed_at
    if error_summary is not None:
        db_scan.error_summary = error_summary
    session.add(db_scan)
    session.commit()
    session.refresh(db_scan)
    return db_scan


# ---------------------------------------------------------------------------
# ArchitectureNode CRUD
# ---------------------------------------------------------------------------


def bulk_create_nodes(
    *, session: Session, nodes: list[ArchitectureNode]
) -> list[ArchitectureNode]:
    for node in nodes:
        session.add(node)
    session.commit()
    for node in nodes:
        session.refresh(node)
    return nodes


# ---------------------------------------------------------------------------
# ArchitectureEdge CRUD
# ---------------------------------------------------------------------------


def bulk_create_edges(
    *, session: Session, edges: list[ArchitectureEdge]
) -> list[ArchitectureEdge]:
    for edge in edges:
        session.add(edge)
    session.commit()
    for edge in edges:
        session.refresh(edge)
    return edges


# ---------------------------------------------------------------------------
# SmellFinding CRUD
# ---------------------------------------------------------------------------


def bulk_create_smell_findings(
    *, session: Session, findings: list[SmellFinding]
) -> list[SmellFinding]:
    for finding in findings:
        session.add(finding)
    session.commit()
    for finding in findings:
        session.refresh(finding)
    return findings


# ---------------------------------------------------------------------------
# Snapshot CRUD
# ---------------------------------------------------------------------------


def create_snapshot(
    *,
    session: Session,
    project_id: uuid.UUID,
    scan_run_id: uuid.UUID,
    name: str,
    created_by: uuid.UUID,
) -> Snapshot:
    db_snapshot = Snapshot(
        project_id=project_id,
        scan_run_id=scan_run_id,
        name=name,
        created_by=created_by,
    )
    session.add(db_snapshot)
    session.commit()
    session.refresh(db_snapshot)
    return db_snapshot
