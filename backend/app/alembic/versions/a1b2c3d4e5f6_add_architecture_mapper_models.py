"""Add architecture mapper models

Revision ID: a1b2c3d4e5f6
Revises: 1a31ce608336
Create Date: 2024-08-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes

# revision identifiers, used by Alembic.
revision = "a1b2c3d4e5f6"
down_revision = "1a31ce608336"
branch_labels = None
depends_on = None


def upgrade():
    # project table
    op.create_table(
        "project",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("owner_id", sa.UUID(), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(length=1000), nullable=True),
        sa.Column("primary_language", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
        sa.Column("repo_source_type", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
        sa.Column("repo_reference", sqlmodel.sql.sqltypes.AutoString(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["owner_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    # scanrun table
    op.create_table(
        "scanrun",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=50), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_summary", sqlmodel.sql.sqltypes.AutoString(length=2000), nullable=True),
        sa.Column("scanner_version", sqlmodel.sql.sqltypes.AutoString(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    # architecturenode table
    op.create_table(
        "architecturenode",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("scan_run_id", sa.UUID(), nullable=False),
        sa.Column("node_type", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=500), nullable=False),
        sa.Column("display_name", sqlmodel.sql.sqltypes.AutoString(length=500), nullable=False),
        sa.Column("parent_node_id", sa.UUID(), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["parent_node_id"], ["architecturenode.id"], name="fk_architecturenode_parent"
        ),
        sa.ForeignKeyConstraint(["scan_run_id"], ["scanrun.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    # architectureedge table
    op.create_table(
        "architectureedge",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("scan_run_id", sa.UUID(), nullable=False),
        sa.Column("source_node_id", sa.UUID(), nullable=False),
        sa.Column("target_node_id", sa.UUID(), nullable=False),
        sa.Column("edge_type", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("label", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["source_node_id"],
            ["architecturenode.id"],
            name="fk_architectureedge_source",
        ),
        sa.ForeignKeyConstraint(
            ["target_node_id"],
            ["architecturenode.id"],
            name="fk_architectureedge_target",
        ),
        sa.ForeignKeyConstraint(["scan_run_id"], ["scanrun.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    # smellfinding table
    op.create_table(
        "smellfinding",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("scan_run_id", sa.UUID(), nullable=False),
        sa.Column("smell_type", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(length=500), nullable=False),
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(length=2000), nullable=False),
        sa.Column("severity", sqlmodel.sql.sqltypes.AutoString(length=50), nullable=False),
        sa.Column("rationale", sqlmodel.sql.sqltypes.AutoString(length=2000), nullable=True),
        sa.Column("affected_node_ids", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["scan_run_id"], ["scanrun.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    # snapshot table
    op.create_table(
        "snapshot",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("scan_run_id", sa.UUID(), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["user.id"]),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scan_run_id"], ["scanrun.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade():
    op.drop_table("snapshot")
    op.drop_table("smellfinding")
    op.drop_table("architectureedge")
    op.drop_table("architecturenode")
    op.drop_table("scanrun")
    op.drop_table("project")
