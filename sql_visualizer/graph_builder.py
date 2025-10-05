"""
SQL Transformation Visualizer — Graph builder

Constructs a directed lineage graph from parsed SQL lineage objects.
Nodes represent tables or views; edges represent data flow from source to target.

Dependencies: networkx
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Set, Tuple

import networkx as nx

from sql_visualizer.sql_parser import FileLineage, lineage_edges

# def build_lineage_graph(files: List[FileLineage]) -> nx.DiGraph:
#     G = nx.DiGraph()
#     for src, tgt, path, idx in lineage_edges(files):
#         if src == tgt:  # ignore self-dependencies
#             continue
#         G.add_node(src, type="source")
#         G.add_node(tgt, type="target")
#         G.add_edge(src, tgt, file=str(path), stmt_idx=idx)
#     return G


def build_lineage_graph(files: List[FileLineage]) -> nx.DiGraph:
    """Build a directed graph (source -> target)."""
    G = nx.DiGraph()

    for src, tgt, path, idx in lineage_edges(files):
        G.add_node(src, type="source")
        G.add_node(tgt, type="target")
        G.add_edge(
            src,
            tgt,
            file=str(path),
            stmt_idx=idx,
        )
    return G


def summarize_graph(G: nx.DiGraph, limit: int = 20) -> str:
    """Return a simple textual summary of the DAG."""
    nodes = len(G.nodes)
    edges = len(G.edges)
    lines = [f"Graph has {nodes} nodes and {edges} edges"]

    lines.append("\nSample edges:")
    for i, (u, v, data) in enumerate(G.edges(data=True)):
        if i >= limit:
            break
        lines.append(f"  {u} -> {v}  ({data.get('file')})")
    return "\n".join(lines)


def export_graphviz(G: nx.DiGraph, out_path: Path) -> None:
    """Export graph to Graphviz DOT format for visualization."""
    nx.drawing.nx_pydot.write_dot(G, out_path)


def export_json(G: nx.DiGraph, out_path: Path) -> None:
    """Export graph structure as JSON (node-link format)."""
    import json

    data = nx.node_link_data(G, edges="links")
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")


if __name__ == "__main__":
    import argparse
    import json

    from sql_visualizer.sql_parser import parse_folder

    ap = argparse.ArgumentParser(description="Build and export SQL lineage graph")
    ap.add_argument("root", type=Path, help="Folder containing SQL files")
    ap.add_argument("--out", type=Path, default=Path("lineage.dot"))
    args = ap.parse_args()

    files = parse_folder(args.root, dialect="bigquery")
    G = build_lineage_graph(files)

    print(summarize_graph(G))

    export_graphviz(G, args.out)
    print(f"Graphviz exported to {args.out}")
