"""
Graph builder for column-level lineage visualization.

Converts lineage data into streamlit-agraph Node and Edge objects
for interactive rendering.
"""

from streamlit_agraph import Node, Edge, Config

# Layer colors
LAYER_COLORS = {
    "source": "#4A90D9",      # blue
    "staging": "#27AE60",     # green
    "intermediate": "#F39C12", # orange
    "mart": "#E74C3C",        # red
    "other": "#95A5A6",       # gray
}

LAYER_ORDER = ["source", "staging", "intermediate", "mart", "other"]


def build_model_dag(lineage_data: dict) -> tuple[list[Node], list[Edge], Config]:
    """Build a model-level DAG (no columns, just model boxes and edges)."""
    nodes = []
    edges = []

    for uid, node in lineage_data["nodes"].items():
        layer = node["layer"]
        color = LAYER_COLORS.get(layer, LAYER_COLORS["other"])
        col_count = len(node["columns"])
        label = f"{node['name']}\n({col_count} cols)"

        nodes.append(Node(
            id=uid,
            label=label,
            size=25,
            color=color,
            shape="box",
            font={"size": 12, "color": "#FFFFFF"},
        ))

    for parent, child in lineage_data["model_edges"]:
        edges.append(Edge(
            source=parent,
            target=child,
            color="#888888",
            width=1.5,
        ))

    config = Config(
        width=1200,
        height=700,
        directed=True,
        physics=True,
        hierarchical=True,
        nodeHighlightBehavior=True,
        highlightColor="#FFD700",
    )

    return nodes, edges, config


def build_column_trace_graph(
    lineage_data: dict,
    paths: list[list[dict]],
    direction: str = "upstream",
) -> tuple[list[Node], list[Edge], Config]:
    """
    Build a graph showing column-level trace paths.
    Each node is a (model, column) pair.
    """
    nodes_dict = {}
    edges_set = set()

    for path in paths:
        for i, step in enumerate(path):
            node_id = f"{step['model']}::{step['column']}"
            if node_id not in nodes_dict:
                layer = step["layer"]
                color = LAYER_COLORS.get(layer, LAYER_COLORS["other"])
                label = f"{step['model_name']}\n.{step['column']}"

                nodes_dict[node_id] = Node(
                    id=node_id,
                    label=label,
                    size=22,
                    color=color,
                    shape="box",
                    font={"size": 11, "color": "#FFFFFF"},
                )

            # Add edge to next step
            if i < len(path) - 1:
                next_step = path[i + 1]
                next_id = f"{next_step['model']}::{next_step['column']}"
                if direction == "upstream":
                    edge_key = (node_id, next_id)
                else:
                    edge_key = (next_id, node_id)
                edges_set.add(edge_key)

    nodes = list(nodes_dict.values())
    edges = [
        Edge(source=src, target=tgt, color="#FFD700", width=2)
        for src, tgt in edges_set
    ]

    config = Config(
        width=1200,
        height=500,
        directed=True,
        physics=True,
        hierarchical=True,
        nodeHighlightBehavior=True,
        highlightColor="#FFD700",
    )

    return nodes, edges, config


def build_full_column_dag(
    lineage_data: dict,
    highlight_model: str | None = None,
    highlight_column: str | None = None,
) -> tuple[list[Node], list[Edge], Config]:
    """
    Build the full column-level DAG for all models.
    Optionally highlight a specific model/column.
    """
    nodes = []
    edges = []
    highlight_nodes = set()

    # If highlighting, pre-compute which nodes are in the highlight path
    if highlight_model and highlight_column:
        from lineage_parser import trace_column_upstream, trace_column_downstream
        up_paths = trace_column_upstream(lineage_data, highlight_model, highlight_column)
        down_paths = trace_column_downstream(lineage_data, highlight_model, highlight_column)
        for path in up_paths + down_paths:
            for step in path:
                highlight_nodes.add(f"{step['model']}::{step['column']}")

    for uid, node_data in lineage_data["nodes"].items():
        layer = node_data["layer"]
        base_color = LAYER_COLORS.get(layer, LAYER_COLORS["other"])

        for col in node_data["columns"]:
            node_id = f"{uid}::{col}"
            is_highlighted = not highlight_nodes or node_id in highlight_nodes
            color = base_color if is_highlighted else "#D5D8DC"
            opacity = 1.0 if is_highlighted else 0.3

            nodes.append(Node(
                id=node_id,
                label=f"{node_data['name']}.{col}",
                size=15 if is_highlighted else 8,
                color=color,
                shape="dot",
                font={
                    "size": 9 if is_highlighted else 6,
                    "color": "#333" if is_highlighted else "#AAA",
                },
            ))

    for src_uid, src_col, tgt_uid, tgt_col in lineage_data["column_edges"]:
        src_id = f"{src_uid}::{src_col}"
        tgt_id = f"{tgt_uid}::{tgt_col}"
        is_highlighted = not highlight_nodes or (
            src_id in highlight_nodes and tgt_id in highlight_nodes
        )

        edges.append(Edge(
            source=src_id,
            target=tgt_id,
            color="#FFD700" if is_highlighted else "#D5D8DC",
            width=2 if is_highlighted else 0.5,
        ))

    config = Config(
        width=1200,
        height=700,
        directed=True,
        physics=True,
        hierarchical=False,
        nodeHighlightBehavior=True,
        highlightColor="#FFD700",
    )

    return nodes, edges, config


def get_model_detail_table(lineage_data: dict, model_uid: str) -> list[dict]:
    """
    Build a table of column details for a model:
    [{"column": ..., "upstream": ..., "downstream": ...}, ...]
    """
    node = lineage_data["nodes"].get(model_uid)
    if not node:
        return []

    # Build downstream index
    downstream_index = {}
    for src_uid, src_col, tgt_uid, tgt_col in lineage_data["column_edges"]:
        key = (src_uid, src_col)
        if key not in downstream_index:
            downstream_index[key] = []
        tgt_name = lineage_data["nodes"].get(tgt_uid, {}).get("name", tgt_uid)
        downstream_index[key].append(f"{tgt_name}.{tgt_col}")

    rows = []
    for col in node["columns"]:
        # Upstream
        upstreams = node.get("column_lineage", {}).get(col, [])
        upstream_str = ", ".join(
            f"{lineage_data['nodes'].get(u['upstream_model'], {}).get('name', u['upstream_model'])}.{u['upstream_column']}"
            for u in upstreams
        ) if upstreams else "(source / no upstream)"

        # Downstream
        ds_list = downstream_index.get((model_uid, col), [])
        downstream_str = ", ".join(ds_list) if ds_list else "(terminal / no downstream)"

        rows.append({
            "Column": col,
            "Upstream": upstream_str,
            "Downstream": downstream_str,
        })

    return rows
