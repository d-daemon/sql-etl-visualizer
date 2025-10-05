"""
SQL Transformation Visualizer — SQL parser

Parses BigQuery SQL files to extract:
- targets: tables/views written by a statement (CREATE [OR REPLACE] TABLE/VIEW AS SELECT, INSERT INTO, MERGE INTO)
- sources: tables read by a statement (FROM, JOIN, subqueries)
- ctes: CTE name -> set of tables used inside it

Returns per-file and per-statement lineage suitable for graph building.

Dependencies: sqlglot>=25.0.0
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

import sqlglot
from sqlglot import exp


# ----------------------------
# Data models
# ----------------------------

@dataclass
class StatementLineage:
    idx: int  # statement index in file
    raw_sql: str
    targets: Set[str] = field(default_factory=set)
    sources: Set[str] = field(default_factory=set)
    ctes: Dict[str, Set[str]] = field(default_factory=dict)  # CTE -> underlying tables


@dataclass
class FileLineage:
    file_path: Path
    statements: List[StatementLineage]
    errors: List[str] = field(default_factory=list)

    @property
    def all_targets(self) -> Set[str]:
        out: Set[str] = set()
        for s in self.statements:
            out.update(s.targets)
        return out

    @property
    def all_sources(self) -> Set[str]:
        out: Set[str] = set()
        for s in self.statements:
            out.update(s.sources)
        return out


# ----------------------------
# Helpers
# ----------------------------

def _table_fqn(table: exp.Table) -> str:
    """Return normalized fully-qualified name if possible.

    BigQuery formats supported:
      project.dataset.table
      dataset.table
      table
    """
    # sqlglot stores parts reversed in .parts (table, db, catalog)
    parts: List[str] = []
    if table.this:
        parts.append(table.this.name)
    if table.db:
        parts.append(table.db)
    if table.catalog:
        parts.append(table.catalog)
    return ".".join(reversed(parts)) if parts else table.sql(dialect="bigquery")


def _collect_source_tables(node: exp.Expression) -> Set[str]:
    """Collect all physical table references under node, excluding CTE names."""
    sources: Set[str] = set()
    for t in node.find_all(exp.Table):
        # Exclude UNNEST and pseudo tables
        if isinstance(t.parent, exp.Unnest):
            continue
        # Exclude CTE references: if table name matches a WITH alias in scope
        if _is_cte_reference(t):
            continue
        sources.add(_table_fqn(t))
    return sources


def _is_cte_reference(t: exp.Table) -> bool:
    # If the table is unqualified and there is a WITH entry above, sqlglot marks it as .is_cte
    try:
        return bool(getattr(t, "is_cte", False))
    except Exception:
        return False


def _extract_targets(stmt: exp.Expression) -> Set[str]:
    targets: Set[str] = set()

    # CREATE [OR REPLACE] TABLE/VIEW <name> AS ...
    for create in stmt.find_all(exp.Create):
        if create.kind and create.kind.upper() in {"TABLE", "VIEW"}:
            if isinstance(create.this, exp.Table):
                targets.add(_table_fqn(create.this))

    # INSERT INTO <table> ...
    for ins in stmt.find_all(exp.Insert):
        if isinstance(ins.this, exp.Table):
            targets.add(_table_fqn(ins.this))

    # MERGE INTO <table> ...
    for mg in stmt.find_all(exp.Merge):
        if isinstance(mg.this, exp.Table):
            targets.add(_table_fqn(mg.this))

    # DELETE/UPDATE target tables are writes too, but usually lineage cares about SELECT-producing targets
    # Uncomment if you want to include them as targets:
    for upd in stmt.find_all(exp.Update):
        if isinstance(upd.this, exp.Table):
            targets.add(_table_fqn(upd.this))
    for dele in stmt.find_all(exp.Delete):
        if isinstance(dele.this, exp.Table):
            targets.add(_table_fqn(dele.this))

    return targets


def _extract_cte_sources(stmt: exp.Expression) -> Dict[str, Set[str]]:
    """Return mapping of CTE name -> set of physical tables used inside it."""
    out: Dict[str, Set[str]] = {}
    with_exp = stmt.args.get("with")
    if not isinstance(with_exp, exp.With):
        return out
    for c in with_exp.find_all(exp.CTE):
        name = c.alias_or_name
        if not name:
            # Fallback
            name = c.this.alias_or_name or "<cte>"
        out[name] = _collect_source_tables(c.this)
    return out


def parse_sql_text(sql_text: str, dialect: str = "bigquery") -> List[StatementLineage]:
    """Parse raw SQL text into per-statement lineage using sqlglot."""
    statements: List[StatementLineage] = []
    parsed: List[exp.Expression] = sqlglot.parse(sql_text, read=dialect, error_level="ignore")

    for idx, stmt in enumerate(parsed):
        try:
            targets = _extract_targets(stmt)
            ctes = _extract_cte_sources(stmt)

            # Sources for the whole statement. This includes sources used inside CTEs and the main query.
            sources = _collect_source_tables(stmt)

            # Remove any CTE names mistakenly included as sources
            cte_names = set(ctes.keys())
            sources = {s for s in sources if s not in cte_names}

            statements.append(
                StatementLineage(
                    idx=idx,
                    raw_sql=str(stmt.sql(dialect=dialect)),
                    targets=targets,
                    sources=sources,
                    ctes=ctes,
                )
            )
        except Exception as e:
            # On per-statement failure, still capture raw SQL
            statements.append(
                StatementLineage(idx=idx, raw_sql=str(stmt), targets=set(), sources=set(), ctes={})
            )
    return statements


def parse_sql_file(path: Path, dialect: str = "bigquery") -> FileLineage:
    text = path.read_text(encoding="utf-8", errors="ignore")
    errors: List[str] = []
    try:
        statements = parse_sql_text(text, dialect=dialect)
    except Exception as e:
        statements = []
        errors.append(f"parse_error: {e}")
    return FileLineage(file_path=path, statements=statements, errors=errors)


def parse_folder(
    root: Path,
    dialect: str = "bigquery",
    patterns: Tuple[str, ...] = ("*.sql",),
    exclude_dirs: Tuple[str, ...] = (".git", ".venv", "venv", "node_modules"),
) -> List[FileLineage]:
    """Scan folder for SQL files and parse lineage.

    Args:
        root: project folder to scan
        dialect: sqlglot dialect, default bigquery
        patterns: filename globs to include
        exclude_dirs: directory names to skip
    """
    root = Path(root)
    results: List[FileLineage] = []

    def _iter_files() -> Iterable[Path]:
        for p in root.rglob("*"):
            if p.is_dir() and p.name in exclude_dirs:
                # Skip walking excluded directories by not yielding their children
                continue
            if p.is_file() and any(p.match(glob) for glob in patterns):
                yield p

    for f in sorted(_iter_files()):
        results.append(parse_sql_file(f, dialect=dialect))
    return results


# ----------------------------
# Convenience: edge extraction
# ----------------------------

def lineage_edges(files: List[FileLineage]) -> Set[Tuple[str, str, Path, int]]:
    """Build directed edges (source -> target) with provenance.

    Returns set of tuples: (source, target, file_path, statement_idx)
    """
    edges: Set[Tuple[str, str, Path, int]] = set()
    for f in files:
        for stmt in f.statements:
            for tgt in stmt.targets:
                for src in stmt.sources:
                    edges.add((src, tgt, f.file_path, stmt.idx))
    return edges


# ----------------------------
# CLI usage (optional)
# ----------------------------
if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Extract SQL lineage from a folder")
    ap.add_argument("root", type=Path, help="Folder to scan")
    ap.add_argument("--dialect", default="bigquery")
    ap.add_argument("--patterns", nargs="*", default=["*.sql"], help="Glob patterns to include")
    args = ap.parse_args()

    files = parse_folder(args.root, dialect=args.dialect, patterns=tuple(args.patterns))

    payload = {
        "files": [
            {
                "file": str(f.file_path),
                "targets": sorted(f.all_targets),
                "sources": sorted(f.all_sources),
                "statements": [
                    {
                        "idx": s.idx,
                        "targets": sorted(s.targets),
                        "sources": sorted(s.sources),
                        "ctes": {k: sorted(v) for k, v in s.ctes.items()},
                    }
                    for s in f.statements
                ],
                "errors": f.errors,
            }
            for f in files
        ]
    }
    print(json.dumps(payload, indent=2))
