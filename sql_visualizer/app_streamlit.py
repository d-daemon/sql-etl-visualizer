from pathlib import Path
from pyvis.network import Network
import streamlit as st
from streamlit.components.v1 import html
import requests  # new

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

def to_mermaid(G) -> str:
    lines = ["graph TD"]
    for src, tgt in G.edges:
        lines.append(f"    {src} --> {tgt}")
    return "\n".join(lines)

def render_mermaid_via_kroki(mermaid_code: str, kroki_url: str) -> None:
    # Kroki POST API: text/plain body -> SVG
    resp = requests.post(f"{kroki_url.rstrip('/')}/mermaid/svg",
                         data=mermaid_code.encode("utf-8"),
                         headers={"Content-Type": "text/plain"}, timeout=30)
    resp.raise_for_status()
    svg = resp.text
    html(svg, height=800, scrolling=True)

def main():
    st.set_page_config(page_title="SQL Transformation Visualizer", layout="wide")
    st.title("SQL Transformation Visualizer")

    folder = st.sidebar.text_input("SQL folder path", "./examples/sql")
    kroki_url = st.sidebar.text_input("Kroki URL", "https://kroki.io")  # allow override to local

    folder_path = Path(folder)
    if not folder_path.exists():
        st.error(f"Folder not found: {folder_path}")
        return

    files = parse_folder(folder_path, dialect="bigquery")
    G = build_lineage_graph(files)
    st.sidebar.success(f"{len(files)} files → {len(G.nodes)} nodes → {len(G.edges)} edges")
    st.text(summarize_graph(G, limit=10))

    tabs = st.tabs(["PyVis", "Mermaid"])
    with tabs[0]:
        net = build_pyvis_graph(G)
        html(net.generate_html(), height=800, scrolling=True)
    with tabs[1]:
        try:
            render_mermaid_via_kroki(to_mermaid(G), kroki_url)
        except requests.RequestException as e:
            st.error(f"Mermaid render failed: {e}")
            st.code(to_mermaid(G), language="mermaid")

if __name__ == "__main__":
    main()
