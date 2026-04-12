"""Python (and JS/TS) code scanner using the ast module."""
from __future__ import annotations

import ast
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

# Libraries that indicate database access
DB_LIBRARIES: set[str] = {
    "sqlalchemy",
    "sqlite3",
    "psycopg2",
    "psycopg",
    "sqlmodel",
    "alembic",
    "databases",
    "tortoise",
    "peewee",
    "django.db",
    "pymongo",
    "motor",
    "aiosqlite",
    "asyncpg",
    "aiomysql",
    "pymysql",
    "cx_Oracle",
    "pyodbc",
    "elasticsearch",
    "cassandra",
    "redis",
}

# Libraries that indicate external integrations
EXTERNAL_LIBRARIES: set[str] = {
    "httpx",
    "requests",
    "aiohttp",
    "boto3",
    "botocore",
    "celery",
    "kafka",
    "confluent_kafka",
    "pika",
    "aio_pika",
    "grpc",
    "stripe",
    "twilio",
    "sendgrid",
    "openai",
    "anthropic",
    "azure",
    "google.cloud",
    "firebase_admin",
    "slack_sdk",
    "github",
    "jira",
    "datadog",
    "sentry_sdk",
    "prometheus_client",
    "authlib",
    "oauthlib",
}


@dataclass
class ScanResult:
    """Aggregated result of scanning a codebase directory."""

    packages: dict[str, list[str]] = field(default_factory=dict)
    imports: dict[str, list[str]] = field(default_factory=dict)
    db_access: dict[str, list[str]] = field(default_factory=dict)
    external_integrations: dict[str, list[str]] = field(default_factory=dict)
    language: str = "python"
    errors: list[str] = field(default_factory=list)


def _root_module(name: str) -> str:
    """Return the top-level module name (e.g. 'sqlalchemy.orm' -> 'sqlalchemy')."""
    return name.split(".")[0]


def _scan_python_file(path: Path) -> tuple[list[str], list[str], list[str]]:
    """
    Parse a single Python file with ast.

    Returns:
        (all_imports, db_imports, external_imports)
    """
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=str(path))
    except SyntaxError:
        return [], [], []

    all_imports: list[str] = []
    db_imports: list[str] = []
    external_imports: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                all_imports.append(alias.name)
                root = _root_module(alias.name)
                if root in DB_LIBRARIES or alias.name in DB_LIBRARIES:
                    db_imports.append(root)
                if root in EXTERNAL_LIBRARIES or alias.name in EXTERNAL_LIBRARIES:
                    external_imports.append(root)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                all_imports.append(node.module)
                root = _root_module(node.module)
                if root in DB_LIBRARIES or node.module in DB_LIBRARIES:
                    db_imports.append(root)
                if root in EXTERNAL_LIBRARIES or node.module in EXTERNAL_LIBRARIES:
                    external_imports.append(root)

    return all_imports, db_imports, external_imports


def _scan_js_ts_file(path: Path) -> tuple[list[str], list[str], list[str]]:
    """
    Basic import extraction for JS/TS files using text parsing.

    Returns:
        (all_imports, db_imports, external_imports)
    """
    js_db = {
        "sequelize",
        "mongoose",
        "typeorm",
        "knex",
        "pg",
        "mysql",
        "mysql2",
        "sqlite3",
        "mongodb",
        "redis",
        "ioredis",
        "prisma",
    }
    js_external = {
        "axios",
        "node-fetch",
        "fetch",
        "aws-sdk",
        "@aws-sdk",
        "stripe",
        "twilio",
        "openai",
        "anthropic",
        "kafka",
        "kafkajs",
        "amqplib",
        "grpc",
        "@grpc",
        "firebase",
        "sendgrid",
        "@sendgrid",
    }

    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [], [], []

    all_imports: list[str] = []
    db_imports: list[str] = []
    external_imports: list[str] = []

    for line in source.splitlines():
        line = line.strip()
        pkg: str | None = None
        if line.startswith("import ") and "from " in line:
            parts = line.split("from ")
            raw = parts[-1].strip().strip("'\"").rstrip(";")
            if not raw.startswith("."):
                pkg = raw.split("/")[0]
        elif line.startswith("require(") or "= require(" in line:
            start = line.find("require(") + len("require(")
            end = line.find(")", start)
            raw = line[start:end].strip().strip("'\"")
            if not raw.startswith("."):
                pkg = raw.split("/")[0]
        if pkg:
            all_imports.append(pkg)
            if pkg in js_db:
                db_imports.append(pkg)
            if pkg in js_external or pkg.startswith("@aws") or pkg.startswith("@grpc"):
                external_imports.append(pkg)

    return all_imports, db_imports, external_imports


def scan_directory(root: str | Path) -> ScanResult:
    """
    Recursively scan a directory for code structure and dependencies.

    Supports Python and JavaScript/TypeScript projects.
    Silently skips files that cannot be parsed.
    """
    root_path = Path(root)
    result = ScanResult()

    if not root_path.is_dir():
        result.errors.append(f"Path is not a directory: {root}")
        return result

    # Detect language from package.json presence
    pkg_json = root_path / "package.json"
    has_package_json = pkg_json.exists()
    if has_package_json:
        result.language = "javascript"
        try:
            pkg_data = json.loads(pkg_json.read_text(encoding="utf-8"))
            deps = {
                **pkg_data.get("dependencies", {}),
                **pkg_data.get("devDependencies", {}),
            }
            for dep in deps:
                root_dep = dep.split("/")[0]
                if root_dep in {
                    "sequelize",
                    "mongoose",
                    "typeorm",
                    "knex",
                    "pg",
                    "mysql",
                    "mysql2",
                    "sqlite3",
                    "mongodb",
                    "redis",
                    "ioredis",
                    "prisma",
                }:
                    result.db_access.setdefault("package.json", []).append(root_dep)
                if root_dep in {
                    "axios",
                    "node-fetch",
                    "stripe",
                    "twilio",
                    "openai",
                    "kafkajs",
                    "amqplib",
                    "firebase",
                    "sendgrid",
                } or dep.startswith("@aws-sdk") or dep.startswith("@grpc"):
                    result.external_integrations.setdefault("package.json", []).append(
                        dep
                    )
        except Exception as exc:  # noqa: BLE001
            result.errors.append(f"Failed to parse package.json: {exc}")

    # Walk the file tree
    skip_dirs = {
        ".git",
        "__pycache__",
        ".venv",
        "venv",
        "env",
        "node_modules",
        ".mypy_cache",
        ".pytest_cache",
        "dist",
        "build",
        ".next",
        ".nuxt",
    }

    for dirpath, dirnames, filenames in os.walk(root_path):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        dir_path = Path(dirpath)
        rel_dir = dir_path.relative_to(root_path)

        for filename in filenames:
            file_path = dir_path / filename
            # Always use "/" as separator so keys are consistent across all maps
            rel_file = str(rel_dir / filename).replace(os.sep, "/")

            if filename.endswith(".py"):
                # Determine package from directory
                parts = list(rel_dir.parts)
                package_name = parts[0] if parts else "."
                result.packages.setdefault(package_name, []).append(rel_file)

                all_imp, db_imp, ext_imp = _scan_python_file(file_path)
                if all_imp:
                    result.imports[rel_file] = list(dict.fromkeys(all_imp))
                if db_imp:
                    result.db_access[rel_file] = list(dict.fromkeys(db_imp))
                if ext_imp:
                    result.external_integrations[rel_file] = list(
                        dict.fromkeys(ext_imp)
                    )

            elif filename.endswith((".js", ".ts", ".jsx", ".tsx")) and has_package_json:
                parts = list(rel_dir.parts)
                package_name = parts[0] if parts else "."
                result.packages.setdefault(package_name, []).append(rel_file)

                all_imp, db_imp, ext_imp = _scan_js_ts_file(file_path)
                if all_imp:
                    result.imports[rel_file] = list(dict.fromkeys(all_imp))
                if db_imp:
                    result.db_access[rel_file] = list(dict.fromkeys(db_imp))
                if ext_imp:
                    result.external_integrations[rel_file] = list(
                        dict.fromkeys(ext_imp)
                    )

    return result
