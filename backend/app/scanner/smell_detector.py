"""Detect architecture smells from nodes and edges."""

import json
import uuid
from collections import defaultdict

from app.models import ArchitectureEdge, ArchitectureNode, SmellFinding


def detect_smells(
    nodes: list[ArchitectureNode],
    edges: list[ArchitectureEdge],
    scan_run_id: uuid.UUID,
) -> list[SmellFinding]:
    """
    Analyze the architecture graph and return a list of SmellFinding objects.

    Detects:
    1. Cyclic Dependencies
    2. Overly Shared Module (in-degree > 5)
    3. Database Access Sprawl (>3 modules touch the DB directly)
    4. God Module (in + out degree > 8)
    5. Missing Abstraction (direct import to deep internal module)
    """
    findings: list[SmellFinding] = []

    # Index nodes
    node_map: dict[uuid.UUID, ArchitectureNode] = {n.id: n for n in nodes}

    # Compute in/out degree for module nodes only
    in_degree: dict[uuid.UUID, int] = defaultdict(int)
    out_degree: dict[uuid.UUID, int] = defaultdict(int)
    dep_adj: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)

    db_accessors: list[uuid.UUID] = []

    for edge in edges:
        if edge.edge_type == "dependency":
            out_degree[edge.source_node_id] += 1
            in_degree[edge.target_node_id] += 1
            dep_adj[edge.source_node_id].append(edge.target_node_id)

        if edge.edge_type == "database_access":
            db_accessors.append(edge.source_node_id)

    # -----------------------------------------------------------------------
    # 1. Cyclic Dependencies (DFS with full cycle path collection)
    # -----------------------------------------------------------------------
    visited: set[uuid.UUID] = set()
    rec_stack: set[uuid.UUID] = set()
    cycle_nodes: set[uuid.UUID] = set()
    path_stack: list[uuid.UUID] = []
    path_index: dict[uuid.UUID, int] = {}

    def _dfs(node_id: uuid.UUID) -> None:
        visited.add(node_id)
        rec_stack.add(node_id)
        path_index[node_id] = len(path_stack)
        path_stack.append(node_id)

        for neighbour in dep_adj.get(node_id, []):
            if neighbour not in visited:
                _dfs(neighbour)
            elif neighbour in rec_stack:
                # Collect all nodes that form this cycle
                cycle_start = path_index[neighbour]
                cycle_nodes.update(path_stack[cycle_start:])

        rec_stack.discard(node_id)
        path_index.pop(node_id, None)
        path_stack.pop()

    for nid in list(dep_adj.keys()):
        if nid not in visited:
            _dfs(nid)

    if cycle_nodes:
        sorted_cycle_nodes = sorted(cycle_nodes, key=str)
        affected = [str(nid) for nid in sorted_cycle_nodes]
        names = [
            node_map[nid].display_name for nid in sorted_cycle_nodes if nid in node_map
        ]
        findings.append(
            SmellFinding(
                scan_run_id=scan_run_id,
                smell_type="cyclic_dependency",
                title="Cyclic Dependencies Detected",
                description=(
                    f"Circular import chains found among: {', '.join(names[:5])}"
                    f"{'...' if len(names) > 5 else ''}."
                ),
                severity="high",
                rationale=(
                    "Cyclic dependencies make modules tightly coupled, hinder "
                    "testing, and can cause import errors at runtime."
                ),
                affected_node_ids=json.dumps(affected),
            )
        )

    # -----------------------------------------------------------------------
    # 2. Overly Shared Module (in-degree > 5)
    # -----------------------------------------------------------------------
    for node_id, count in in_degree.items():
        if count > 5 and node_id in node_map:
            node = node_map[node_id]
            findings.append(
                SmellFinding(
                    scan_run_id=scan_run_id,
                    smell_type="overly_shared_module",
                    title=f"Overly Shared Module: {node.display_name}",
                    description=(
                        f"Module '{node.display_name}' is imported by {count} other "
                        "modules, making it a high-coupling central dependency."
                    ),
                    severity="medium",
                    rationale=(
                        "Modules with very high fan-in are hard to change without "
                        "ripple effects across the codebase. Consider splitting "
                        "responsibilities."
                    ),
                    affected_node_ids=json.dumps([str(node_id)]),
                )
            )

    # -----------------------------------------------------------------------
    # 3. Database Access Sprawl (>3 modules access DB directly)
    # -----------------------------------------------------------------------
    unique_db_accessors = list(dict.fromkeys(db_accessors))
    if len(unique_db_accessors) > 3:
        names = [
            node_map[nid].display_name
            for nid in unique_db_accessors
            if nid in node_map
        ]
        findings.append(
            SmellFinding(
                scan_run_id=scan_run_id,
                smell_type="database_access_sprawl",
                title="Database Access Sprawl",
                description=(
                    f"{len(unique_db_accessors)} modules access the database directly: "
                    f"{', '.join(names[:5])}{'...' if len(names) > 5 else ''}."
                ),
                severity="high",
                rationale=(
                    "Spreading database access across many modules bypasses the "
                    "repository/service layer, leading to duplicated queries and "
                    "difficulty enforcing data invariants."
                ),
                affected_node_ids=json.dumps([str(nid) for nid in unique_db_accessors]),
            )
        )

    # -----------------------------------------------------------------------
    # 4. God Module (in + out > 8)
    # -----------------------------------------------------------------------
    all_node_ids = set(in_degree.keys()) | set(out_degree.keys())
    for node_id in all_node_ids:
        total = in_degree[node_id] + out_degree[node_id]
        if total > 8 and node_id in node_map:
            node = node_map[node_id]
            findings.append(
                SmellFinding(
                    scan_run_id=scan_run_id,
                    smell_type="god_module",
                    title=f"God Module: {node.display_name}",
                    description=(
                        f"Module '{node.display_name}' has {in_degree[node_id]} "
                        f"incoming and {out_degree[node_id]} outgoing dependencies "
                        f"(total {total})."
                    ),
                    severity="high",
                    rationale=(
                        "A module with both high fan-in and fan-out violates the "
                        "Single Responsibility Principle and becomes a bottleneck "
                        "for development and testing."
                    ),
                    affected_node_ids=json.dumps([str(node_id)]),
                )
            )

    # -----------------------------------------------------------------------
    # 5. Missing Abstraction (direct import to module more than 2 levels deep)
    # -----------------------------------------------------------------------
    for edge in edges:
        if edge.edge_type != "dependency":
            continue
        target = node_map.get(edge.target_node_id)
        if target is None:
            continue
        depth = target.name.count("/") + target.name.count(".")
        if depth > 2:
            source = node_map.get(edge.source_node_id)
            if source:
                findings.append(
                    SmellFinding(
                        scan_run_id=scan_run_id,
                        smell_type="missing_abstraction",
                        title=f"Direct Deep Import: {source.display_name} → {target.display_name}",
                        description=(
                            f"'{source.display_name}' imports directly from "
                            f"'{target.name}', which is nested {depth} levels deep."
                        ),
                        severity="low",
                        rationale=(
                            "Importing from deeply nested internal modules couples "
                            "callers to implementation details. Expose a public API "
                            "at a higher level instead."
                        ),
                        affected_node_ids=json.dumps(
                            [str(edge.source_node_id), str(edge.target_node_id)]
                        ),
                    )
                )

    return findings
