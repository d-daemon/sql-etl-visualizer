"""
SQL Transformation Visualizer — Command Line Interface
"""
from __future__ import annotations

import argparse
from pathlib import Path

from sql_visualizer.sql_parser import parse_folder
from sql_visualizer.graph_builder import build_lineage_graph, summarize_graph, export_graphviz, export_json


def export_mermaid(G, out_path: Path) -> None:
    """Export DAG as Mermaid Markdown (graph TD)."""
    lines = ["graph TD"]
    for src, tgt in G.edges:
        lines.append(f"    {src} --> {tgt}")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="SQL Transformation Visualizer CLI")
    ap.add_argument("folder", type=Path, help="Path to folder containing SQL ETL scripts")
    ap.add_argument("--json", type=Path, help="Optional path to export JSON graph")
    ap.add_argument("--dot", type=Path, help="Optional path to export Graphviz DOT file")
    ap.add_argument("--mmd", type=Path, help="Optional path to export Mermaid (.mmd) file")
    ap.add_argument("--limit", type=int, default=20, help="Max edges to show in console summary")
    args = ap.parse_args()

    print(f"Scanning folder: {args.folder}")
    files = parse_folder(args.folder, dialect="bigquery")
    print(f"Parsed {len(files)} SQL files")

    G = build_lineage_graph(files)
    print(summarize_graph(G, limit=args.limit))

    if args.json:
        export_json(G, args.json)
        print(f"JSON exported to {args.json}")

    if args.dot:
        export_graphviz(G, args.dot)
        print(f"DOT exported to {args.dot}")

    if args.mmd:
        export_mermaid(G, args.mmd)
        print(f"Mermaid exported to {args.mmd}")


if __name__ == "__main__":
    main()
