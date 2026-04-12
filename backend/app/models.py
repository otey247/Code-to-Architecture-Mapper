import uuid
from datetime import datetime, timezone

from pydantic import EmailStr
from sqlalchemy import DateTime
from sqlmodel import Field, Relationship, SQLModel


def get_datetime_utc() -> datetime:
    return datetime.now(timezone.utc)


# Shared properties
class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on creation
class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on update, all are optional
class UserUpdate(UserBase):
    email: EmailStr | None = Field(default=None, max_length=255)  # type: ignore[assignment]
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserUpdateMe(SQLModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


# Database model, database table inferred from class name
class User(UserBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
    )
    items: list["Item"] = Relationship(back_populates="owner", cascade_delete=True)
    projects: list["Project"] = Relationship(back_populates="owner", cascade_delete=True)


# Properties to return via API, id is always required
class UserPublic(UserBase):
    id: uuid.UUID
    created_at: datetime | None = None


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


# Shared properties
class ItemBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


# Properties to receive on item creation
class ItemCreate(ItemBase):
    pass


# Properties to receive on item update
class ItemUpdate(ItemBase):
    title: str | None = Field(default=None, min_length=1, max_length=255)  # type: ignore[assignment]


# Database model, database table inferred from class name
class Item(ItemBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
    )
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    owner: User | None = Relationship(back_populates="items")


# Properties to return via API, id is always required
class ItemPublic(ItemBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime | None = None


class ItemsPublic(SQLModel):
    data: list[ItemPublic]
    count: int


# Generic message
class Message(SQLModel):
    message: str


# JSON payload containing access token
class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token
class TokenPayload(SQLModel):
    sub: str | None = None


class NewPassword(SQLModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


# ---------------------------------------------------------------------------
# Project models
# ---------------------------------------------------------------------------


class ProjectBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    primary_language: str | None = Field(default=None, max_length=100)
    repo_source_type: str | None = Field(default=None, max_length=100)
    repo_reference: str | None = Field(default=None, max_length=500)


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    primary_language: str | None = Field(default=None, max_length=100)
    repo_source_type: str | None = Field(default=None, max_length=100)
    repo_reference: str | None = Field(default=None, max_length=500)


class Project(ProjectBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore[call-arg]
    )
    updated_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore[call-arg]
    )
    owner: User | None = Relationship(back_populates="projects")
    scan_runs: list["ScanRun"] = Relationship(
        back_populates="project", cascade_delete=True
    )


class ProjectPublic(ProjectBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ProjectsPublic(SQLModel):
    data: list[ProjectPublic]
    count: int


# ---------------------------------------------------------------------------
# ScanRun models
# ---------------------------------------------------------------------------


class ScanRun(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(
        foreign_key="project.id", nullable=False, ondelete="CASCADE"
    )
    status: str = Field(default="pending", max_length=50)
    started_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # type: ignore[call-arg]
    )
    completed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # type: ignore[call-arg]
    )
    error_summary: str | None = Field(default=None, max_length=2000)
    scanner_version: str = Field(default="1.0.0", max_length=50)
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore[call-arg]
    )
    project: Project | None = Relationship(back_populates="scan_runs")
    architecture_nodes: list["ArchitectureNode"] = Relationship(
        back_populates="scan_run", cascade_delete=True
    )
    architecture_edges: list["ArchitectureEdge"] = Relationship(
        back_populates="scan_run", cascade_delete=True
    )
    smell_findings: list["SmellFinding"] = Relationship(
        back_populates="scan_run", cascade_delete=True
    )
    snapshots: list["Snapshot"] = Relationship(
        back_populates="scan_run", cascade_delete=True
    )


class ScanRunPublic(SQLModel):
    id: uuid.UUID
    project_id: uuid.UUID
    status: str
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_summary: str | None = None
    scanner_version: str
    created_at: datetime | None = None


class ScanRunsPublic(SQLModel):
    data: list[ScanRunPublic]
    count: int


# ---------------------------------------------------------------------------
# ArchitectureNode models
# ---------------------------------------------------------------------------


class ArchitectureNode(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    scan_run_id: uuid.UUID = Field(
        foreign_key="scanrun.id", nullable=False, ondelete="CASCADE"
    )
    node_type: str = Field(max_length=100)
    name: str = Field(max_length=500)
    display_name: str = Field(max_length=500)
    parent_node_id: uuid.UUID | None = Field(
        default=None,
        foreign_key="architecturenode.id",
        nullable=True,
    )
    metadata_json: str | None = Field(default=None)
    scan_run: ScanRun | None = Relationship(back_populates="architecture_nodes")
    source_edges: list["ArchitectureEdge"] = Relationship(
        back_populates="source_node",
        sa_relationship_kwargs={
            "primaryjoin": "ArchitectureEdge.source_node_id == ArchitectureNode.id",
            "foreign_keys": "[ArchitectureEdge.source_node_id]",
        },
    )
    target_edges: list["ArchitectureEdge"] = Relationship(
        back_populates="target_node",
        sa_relationship_kwargs={
            "primaryjoin": "ArchitectureEdge.target_node_id == ArchitectureNode.id",
            "foreign_keys": "[ArchitectureEdge.target_node_id]",
        },
    )


class ArchitectureNodePublic(SQLModel):
    id: uuid.UUID
    scan_run_id: uuid.UUID
    node_type: str
    name: str
    display_name: str
    parent_node_id: uuid.UUID | None = None
    metadata_json: str | None = None


# ---------------------------------------------------------------------------
# ArchitectureEdge models
# ---------------------------------------------------------------------------


class ArchitectureEdge(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    scan_run_id: uuid.UUID = Field(
        foreign_key="scanrun.id", nullable=False, ondelete="CASCADE"
    )
    source_node_id: uuid.UUID = Field(
        foreign_key="architecturenode.id", nullable=False
    )
    target_node_id: uuid.UUID = Field(
        foreign_key="architecturenode.id", nullable=False
    )
    edge_type: str = Field(max_length=100)
    label: str | None = Field(default=None, max_length=255)
    metadata_json: str | None = Field(default=None)
    scan_run: ScanRun | None = Relationship(back_populates="architecture_edges")
    source_node: ArchitectureNode | None = Relationship(
        back_populates="source_edges",
        sa_relationship_kwargs={
            "primaryjoin": "ArchitectureEdge.source_node_id == ArchitectureNode.id",
            "foreign_keys": "[ArchitectureEdge.source_node_id]",
        },
    )
    target_node: ArchitectureNode | None = Relationship(
        back_populates="target_edges",
        sa_relationship_kwargs={
            "primaryjoin": "ArchitectureEdge.target_node_id == ArchitectureNode.id",
            "foreign_keys": "[ArchitectureEdge.target_node_id]",
        },
    )


class ArchitectureEdgePublic(SQLModel):
    id: uuid.UUID
    scan_run_id: uuid.UUID
    source_node_id: uuid.UUID
    target_node_id: uuid.UUID
    edge_type: str
    label: str | None = None
    metadata_json: str | None = None


# ---------------------------------------------------------------------------
# SmellFinding models
# ---------------------------------------------------------------------------


class SmellFinding(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    scan_run_id: uuid.UUID = Field(
        foreign_key="scanrun.id", nullable=False, ondelete="CASCADE"
    )
    smell_type: str = Field(max_length=100)
    title: str = Field(max_length=500)
    description: str = Field(max_length=2000)
    severity: str = Field(default="medium", max_length=50)
    rationale: str | None = Field(default=None, max_length=2000)
    affected_node_ids: str | None = Field(default=None)
    metadata_json: str | None = Field(default=None)
    scan_run: ScanRun | None = Relationship(back_populates="smell_findings")


class SmellFindingPublic(SQLModel):
    id: uuid.UUID
    scan_run_id: uuid.UUID
    smell_type: str
    title: str
    description: str
    severity: str
    rationale: str | None = None
    affected_node_ids: str | None = None
    metadata_json: str | None = None


class SmellFindingsPublic(SQLModel):
    data: list[SmellFindingPublic]
    count: int


# ---------------------------------------------------------------------------
# Snapshot models
# ---------------------------------------------------------------------------


class Snapshot(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(
        foreign_key="project.id", nullable=False, ondelete="CASCADE"
    )
    scan_run_id: uuid.UUID = Field(
        foreign_key="scanrun.id", nullable=False, ondelete="CASCADE"
    )
    name: str = Field(max_length=255)
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore[call-arg]
    )
    created_by: uuid.UUID = Field(foreign_key="user.id", nullable=False)
    scan_run: ScanRun | None = Relationship(back_populates="snapshots")


class SnapshotPublic(SQLModel):
    id: uuid.UUID
    project_id: uuid.UUID
    scan_run_id: uuid.UUID
    name: str
    created_at: datetime | None = None
    created_by: uuid.UUID


class SnapshotsPublic(SQLModel):
    data: list[SnapshotPublic]
    count: int


# ---------------------------------------------------------------------------
# GraphData (API response model)
# ---------------------------------------------------------------------------


class GraphData(SQLModel):
    nodes: list[ArchitectureNodePublic]
    edges: list[ArchitectureEdgePublic]
    scan_run_id: uuid.UUID
