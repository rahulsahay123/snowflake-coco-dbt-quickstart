"""
Column-Level Lineage Explorer — Streamlit App

Interactive visualization of column-level lineage for dbt projects.
Parses manifest.json + catalog.json, uses sqlglot for column tracing,
and renders interactive graphs with streamlit-agraph.
"""

import sys
from pathlib import Path

import streamlit as st
import pandas as pd

# Add lineage_app to path so imports work when run from project root
sys.path.insert(0, str(Path(__file__).parent))

from lineage_parser import (
    build_full_lineage,
    trace_column_upstream,
    trace_column_downstream,
    short_name,
)
from graph_builder import (
    build_model_dag,
    build_column_trace_graph,
    get_model_detail_table,
    LAYER_COLORS,
    LAYER_ORDER,
)

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Column-Level Lineage Explorer",
    page_icon="🔗",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Load data (cached)
# ---------------------------------------------------------------------------

@st.cache_data
def load_lineage(target_dir: str) -> dict:
    return build_full_lineage(target_dir)


def get_target_dir() -> str:
    """Resolve target directory — look for target/ relative to this file's grandparent."""
    app_dir = Path(__file__).parent
    project_dir = app_dir.parent
    target = project_dir / "target"
    if target.exists():
        return str(target)
    # Fallback: current working directory
    cwd_target = Path.cwd() / "target"
    if cwd_target.exists():
        return str(cwd_target)
    return "target"


target_dir = get_target_dir()

try:
    lineage_data = load_lineage(target_dir)
except FileNotFoundError:
    st.error(
        f"Could not find `manifest.json` in `{target_dir}/`. "
        "Run `dbt docs generate` first, then restart this app."
    )
    st.stop()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

st.sidebar.title("Column Lineage Explorer")

# Layer legend
st.sidebar.markdown("### Layer Colors")
for layer in LAYER_ORDER:
    color = LAYER_COLORS[layer]
    st.sidebar.markdown(
        f'<span style="color:{color}; font-weight:bold;">&#9632;</span> {layer.title()}',
        unsafe_allow_html=True,
    )

st.sidebar.markdown("---")

# Stats
total_nodes = len(lineage_data["nodes"])
total_edges = len(lineage_data["column_edges"])
total_columns = sum(len(n["columns"]) for n in lineage_data["nodes"].values())
st.sidebar.metric("Models + Sources", total_nodes)
st.sidebar.metric("Total Columns", total_columns)
st.sidebar.metric("Column-Level Edges", total_edges)

st.sidebar.markdown("---")

# View selector
view = st.sidebar.radio(
    "View",
    ["Model DAG", "Column Trace", "Model Detail"],
    index=0,
)

# ---------------------------------------------------------------------------
# Helper: group models by layer
# ---------------------------------------------------------------------------

def models_by_layer() -> dict[str, list[tuple[str, str]]]:
    grouped = {layer: [] for layer in LAYER_ORDER}
    for uid, node in sorted(lineage_data["nodes"].items()):
        layer = node["layer"]
        grouped.setdefault(layer, []).append((uid, node["name"]))
    return grouped


# ---------------------------------------------------------------------------
# View 1: Model DAG
# ---------------------------------------------------------------------------

if view == "Model DAG":
    st.title("Model-Level DAG")
    st.markdown(
        "Interactive model dependency graph. "
        "Each box is a dbt model or source, colored by layer."
    )

    try:
        from streamlit_agraph import agraph
        nodes, edges, config = build_model_dag(lineage_data)
        agraph(nodes=nodes, edges=edges, config=config)
    except ImportError:
        st.warning(
            "`streamlit-agraph` is not installed. "
            "Install it with `pip install streamlit-agraph` for interactive graphs."
        )
        # Fallback: show as text
        st.markdown("### Model Dependencies")
        for parent, child in lineage_data["model_edges"]:
            p_name = lineage_data["nodes"].get(parent, {}).get("name", parent)
            c_name = lineage_data["nodes"].get(child, {}).get("name", child)
            st.text(f"  {p_name} -> {c_name}")


# ---------------------------------------------------------------------------
# View 2: Column Trace
# ---------------------------------------------------------------------------

elif view == "Column Trace":
    st.title("Column-Level Trace")

    col1, col2 = st.columns(2)

    with col1:
        # Model picker grouped by layer
        grouped = models_by_layer()
        all_models = []
        for layer in LAYER_ORDER:
            for uid, name in grouped.get(layer, []):
                all_models.append((f"[{layer}] {name}", uid))

        model_labels = [m[0] for m in all_models]
        model_uids = [m[1] for m in all_models]

        selected_idx = st.selectbox(
            "Select Model",
            range(len(model_labels)),
            format_func=lambda i: model_labels[i],
        )
        selected_model_uid = model_uids[selected_idx]
        selected_node = lineage_data["nodes"][selected_model_uid]

    with col2:
        columns = selected_node["columns"]
        selected_column = st.selectbox("Select Column", columns)

    direction = st.radio("Trace Direction", ["Upstream", "Downstream"], horizontal=True)

    if st.button("Trace", type="primary") or selected_column:
        if direction == "Upstream":
            paths = trace_column_upstream(lineage_data, selected_model_uid, selected_column)
        else:
            paths = trace_column_downstream(lineage_data, selected_model_uid, selected_column)

        if not paths:
            st.info("No lineage paths found for this column.")
        else:
            st.markdown(f"**Found {len(paths)} lineage path(s)**")

            # Show paths as text
            for i, path in enumerate(paths):
                chain_parts = []
                for step in path:
                    layer_color = LAYER_COLORS.get(step["layer"], "#666")
                    chain_parts.append(
                        f'<span style="color:{layer_color}; font-weight:bold;">'
                        f'{step["model_name"]}</span>.{step["column"]}'
                    )
                sep = " &rarr; " if direction == "Upstream" else " &rarr; "
                st.markdown(f"**Path {i+1}:** " + sep.join(chain_parts), unsafe_allow_html=True)

            # Show interactive graph
            try:
                from streamlit_agraph import agraph
                nodes, edges, config = build_column_trace_graph(
                    lineage_data, paths, direction.lower()
                )
                agraph(nodes=nodes, edges=edges, config=config)
            except ImportError:
                pass

            # Show as table
            st.markdown("### Lineage Table")
            rows = []
            for path in paths:
                for step in path:
                    rows.append({
                        "Layer": step["layer"],
                        "Model": step["model_name"],
                        "Column": step["column"],
                    })
            # Deduplicate
            seen = set()
            unique_rows = []
            for r in rows:
                key = (r["Model"], r["Column"])
                if key not in seen:
                    seen.add(key)
                    unique_rows.append(r)
            st.dataframe(pd.DataFrame(unique_rows), use_container_width=True)


# ---------------------------------------------------------------------------
# View 3: Model Detail
# ---------------------------------------------------------------------------

elif view == "Model Detail":
    st.title("Model Detail View")

    # Model picker
    grouped = models_by_layer()
    all_models = []
    for layer in LAYER_ORDER:
        for uid, name in grouped.get(layer, []):
            all_models.append((f"[{layer}] {name}", uid))

    model_labels = [m[0] for m in all_models]
    model_uids = [m[1] for m in all_models]

    selected_idx = st.selectbox(
        "Select Model",
        range(len(model_labels)),
        format_func=lambda i: model_labels[i],
    )
    selected_model_uid = model_uids[selected_idx]
    selected_node = lineage_data["nodes"][selected_model_uid]

    # Model info
    col1, col2, col3 = st.columns(3)
    col1.metric("Layer", selected_node["layer"].title())
    col2.metric("Columns", len(selected_node["columns"]))
    col3.metric(
        "Lineage Mappings",
        sum(len(v) for v in selected_node.get("column_lineage", {}).values()),
    )

    # Column detail table
    st.markdown("### Column Lineage Detail")
    detail_rows = get_model_detail_table(lineage_data, selected_model_uid)
    if detail_rows:
        df = pd.DataFrame(detail_rows)
        st.dataframe(df, use_container_width=True, height=min(400, 40 * len(detail_rows) + 40))
    else:
        st.info("No column data available for this model.")

    # Upstream dependencies
    st.markdown("### Upstream Dependencies")
    parent_map = {}
    for parent, child in lineage_data["model_edges"]:
        parent_map.setdefault(child, []).append(parent)
    parents = parent_map.get(selected_model_uid, [])
    if parents:
        for p in parents:
            p_node = lineage_data["nodes"].get(p, {})
            color = LAYER_COLORS.get(p_node.get("layer", ""), "#666")
            st.markdown(
                f'- <span style="color:{color}; font-weight:bold;">'
                f'{p_node.get("name", p)}</span> ({p_node.get("layer", "unknown")})',
                unsafe_allow_html=True,
            )
    else:
        st.info("No upstream dependencies (this is a source).")

    # Downstream dependents
    st.markdown("### Downstream Dependents")
    child_map = {}
    for parent, child in lineage_data["model_edges"]:
        child_map.setdefault(parent, []).append(child)
    children = child_map.get(selected_model_uid, [])
    if children:
        for c in children:
            c_node = lineage_data["nodes"].get(c, {})
            color = LAYER_COLORS.get(c_node.get("layer", ""), "#666")
            st.markdown(
                f'- <span style="color:{color}; font-weight:bold;">'
                f'{c_node.get("name", c)}</span> ({c_node.get("layer", "unknown")})',
                unsafe_allow_html=True,
            )
    else:
        st.info("No downstream dependents (this is a terminal model).")
