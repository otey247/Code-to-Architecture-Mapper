"""Map a ScanResult to ArchitectureNode and ArchitectureEdge objects."""
from __future__ import annotations

import uuid

from app.models import ArchitectureEdge, ArchitectureNode
from app.scanner.python_scanner import ScanResult


def build_architecture(
    scan_result: ScanResult, scan_run_id: uuid.UUID
) -> tuple[list[ArchitectureNode], list[ArchitectureEdge]]:
    """
    Convert a ScanResult into lists of ArchitectureNode and ArchitectureEdge.

    Returns (nodes, edges) — not yet persisted to the database.
    """
    nodes: list[ArchitectureNode] = []
    edges: list[ArchitectureEdge] = []

    # Maps for quick lookups
    package_node_map: dict[str, ArchitectureNode] = {}
    module_node_map: dict[str, ArchitectureNode] = {}
    db_node_map: dict[str, ArchitectureNode] = {}
    ext_node_map: dict[str, ArchitectureNode] = {}

    # --- Package nodes ---
    for package_name, modules in scan_result.packages.items():
        pkg_node = ArchitectureNode(
            scan_run_id=scan_run_id,
            node_type="package",
            name=package_name,
            display_name=package_name,
        )
        nodes.append(pkg_node)
        package_node_map[package_name] = pkg_node

        # --- Module nodes ---
        for module_path in modules:
            mod_node = ArchitectureNode(
                scan_run_id=scan_run_id,
                node_type="module",
                name=module_path,
                display_name=module_path.split("/")[-1],
                parent_node_id=pkg_node.id,
            )
            nodes.append(mod_node)
            module_node_map[module_path] = mod_node

    # --- Database virtual nodes ---
    all_db_libs: set[str] = set()
    for libs in scan_result.db_access.values():
        all_db_libs.update(libs)

    for lib in sorted(all_db_libs):
        db_node = ArchitectureNode(
            scan_run_id=scan_run_id,
            node_type="database",
            name=lib,
            display_name=lib,
        )
        nodes.append(db_node)
        db_node_map[lib] = db_node

    # --- External service virtual nodes ---
    all_ext_libs: set[str] = set()
    for libs in scan_result.external_integrations.values():
        all_ext_libs.update(libs)

    for lib in sorted(all_ext_libs):
        ext_node = ArchitectureNode(
            scan_run_id=scan_run_id,
            node_type="external",
            name=lib,
            display_name=lib,
        )
        nodes.append(ext_node)
        ext_node_map[lib] = ext_node

    # --- Dependency edges (module→module imports) ---
    # Build a reverse map: module_name (dotted or path) -> node
    all_module_names = {
        mod_path.replace("/", ".").replace(".py", ""): node
        for mod_path, node in module_node_map.items()
    }

    for module_path, import_list in scan_result.imports.items():
        source_node = module_node_map.get(module_path)
        if source_node is None:
            continue
        for imp in import_list:
            imp_root = imp.split(".")[0]
            target_node = all_module_names.get(imp) or all_module_names.get(imp_root)
            if target_node and target_node.id != source_node.id:
                edge = ArchitectureEdge(
                    scan_run_id=scan_run_id,
                    source_node_id=source_node.id,
                    target_node_id=target_node.id,
                    edge_type="dependency",
                )
                edges.append(edge)

    # --- Database access edges ---
    for module_path, db_libs in scan_result.db_access.items():
        source_node = module_node_map.get(module_path)
        if source_node is None:
            continue
        for lib in db_libs:
            target_node = db_node_map.get(lib)
            if target_node:
                edge = ArchitectureEdge(
                    scan_run_id=scan_run_id,
                    source_node_id=source_node.id,
                    target_node_id=target_node.id,
                    edge_type="database_access",
                    label=lib,
                )
                edges.append(edge)

    # --- External integration edges ---
    for module_path, ext_libs in scan_result.external_integrations.items():
        source_node = module_node_map.get(module_path)
        if source_node is None:
            continue
        for lib in ext_libs:
            target_node = ext_node_map.get(lib)
            if target_node:
                edge = ArchitectureEdge(
                    scan_run_id=scan_run_id,
                    source_node_id=source_node.id,
                    target_node_id=target_node.id,
                    edge_type="integration",
                    label=lib,
                )
                edges.append(edge)

    return nodes, edges


def build_placeholder_architecture(
    project_title: str,
    scan_run_id: uuid.UUID,
) -> tuple[list[ArchitectureNode], list[ArchitectureEdge]]:
    """
    Generate a minimal placeholder architecture when no code is available.
    Creates a simple client→api→database topology based on the project title.
    """
    nodes: list[ArchitectureNode] = []
    edges: list[ArchitectureEdge] = []

    api_node = ArchitectureNode(
        scan_run_id=scan_run_id,
        node_type="service",
        name=f"{project_title}-api",
        display_name=f"{project_title} API",
    )
    client_node = ArchitectureNode(
        scan_run_id=scan_run_id,
        node_type="service",
        name=f"{project_title}-client",
        display_name=f"{project_title} Client",
    )
    db_node = ArchitectureNode(
        scan_run_id=scan_run_id,
        node_type="database",
        name=f"{project_title}-database",
        display_name=f"{project_title} Database",
    )
    nodes.extend([api_node, client_node, db_node])

    edges.append(
        ArchitectureEdge(
            scan_run_id=scan_run_id,
            source_node_id=client_node.id,
            target_node_id=api_node.id,
            edge_type="dependency",
            label="HTTP",
        )
    )
    edges.append(
        ArchitectureEdge(
            scan_run_id=scan_run_id,
            source_node_id=api_node.id,
            target_node_id=db_node.id,
            edge_type="database_access",
            label="SQL",
        )
    )

    return nodes, edges
