"""
SQL Transformation Visualizer — Streamlit UI (PyVis version)
"""
from __future__ import annotations

from pathlib import Path
from pyvis.network import Network
import streamlit as st
from streamlit.components.v1 import html

from sql_visualizer.sql_parser import parse_folder
from sql_visualizer.graph_builder import build_lineage_graph, summarize_graph


def build_pyvis_graph(G):
    net = Network(height="800px", width="100%", directed=True, bgcolor="#111", font_color="white")
    for node in G.nodes:
        net.add_node(node, label=node, title=node)
    for src, tgt, data in G.edges(data=True):
        net.add_edge(src, tgt, title=Path(data.get("file", "")).name)
    net.repulsion(node_distance=200, spring_length=150)
    return net


def main():
    st.set_page_config(page_title="SQL Transformation Visualizer", layout="wide")
    st.title("SQL Transformation Visualizer")

    folder = st.sidebar.text_input("SQL folder path", "./examples/sql")
    folder_path = Path(folder)

    if not folder_path.exists():
        st.error(f"Folder not found: {folder_path}")
        return

    files = parse_folder(folder_path, dialect="bigquery")
    G = build_lineage_graph(files)
    st.sidebar.success(f"{len(files)} files → {len(G.nodes)} nodes → {len(G.edges)} edges")
    st.text(summarize_graph(G, limit=10))

    search = st.sidebar.text_input("Search table name")
    if search and search in G.nodes:
        st.sidebar.write(f"Upstream: {list(G.predecessors(search))}")
        st.sidebar.write(f"Downstream: {list(G.successors(search))}")

    net = build_pyvis_graph(G)
    html_str = net.generate_html()
    html(html_str, height=800, scrolling=True)


if __name__ == "__main__":
    main()
