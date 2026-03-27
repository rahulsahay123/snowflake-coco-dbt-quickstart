"""
Column-level lineage parser for dbt projects.

Parses manifest.json and catalog.json to extract model-level graph,
then uses sqlglot to parse compiled SQL and trace column-level lineage
through CTEs, JOINs, aliases, and aggregations.
"""

import json
from pathlib import Path
from collections import defaultdict

import sqlglot
from sqlglot import exp


# ---------------------------------------------------------------------------
# Data loaders
# ---------------------------------------------------------------------------

def load_manifest(target_dir: str) -> dict:
    with open(Path(target_dir) / "manifest.json") as f:
        return json.load(f)


def load_catalog(target_dir: str) -> dict:
    with open(Path(target_dir) / "catalog.json") as f:
        return json.load(f)


def get_models(manifest: dict) -> dict:
    return {
        k: v for k, v in manifest["nodes"].items()
        if v["resource_type"] == "model"
    }


def get_sources(manifest: dict) -> dict:
    return dict(manifest.get("sources", {}))


def get_catalog_columns(catalog: dict) -> dict[str, list[str]]:
    result = {}
    for section in ("nodes", "sources"):
        for uid, node in catalog.get(section, {}).items():
            result[uid] = [c.upper() for c in node.get("columns", {}).keys()]
    return result


def short_name(unique_id: str) -> str:
    return unique_id.split(".")[-1]


# ---------------------------------------------------------------------------
# SQL analysis helpers
# ---------------------------------------------------------------------------

def _get_from_and_join_tables(select_node: exp.Select) -> dict[str, str]:
    """
    From a SELECT node, extract all referenced tables/CTEs and their aliases.
    Returns {ALIAS_OR_NAME: TABLE_NAME} e.g. {"O": "ORDERS", "ORDERS": "ORDERS"}
    """
    tables = {}

    # FROM clause
    from_clause = select_node.find(exp.From)
    if from_clause:
        for table in from_clause.find_all(exp.Table):
            name = table.name.upper()
            alias = table.alias.upper() if table.alias else name
            tables[alias] = name
            if alias != name:
                tables[name] = name  # also map unaliased name

    # JOIN clauses
    for join in select_node.find_all(exp.Join):
        table = join.find(exp.Table)
        if table:
            name = table.name.upper()
            alias = table.alias.upper() if table.alias else name
            tables[alias] = name
            if alias != name:
                tables[name] = name

    return tables


def _get_cte_definitions(parsed: exp.Expression) -> dict[str, exp.CTE]:
    """Return {CTE_NAME_UPPER: cte_node} for all CTEs in the query."""
    ctes = {}
    for cte in parsed.find_all(exp.CTE):
        alias = cte.alias
        if alias:
            ctes[alias.upper()] = cte
    return ctes


def _get_cte_select(cte: exp.CTE) -> exp.Select | None:
    """Get the SELECT statement inside a CTE."""
    inner = cte.this
    if isinstance(inner, exp.Select):
        return inner
    return inner.find(exp.Select) if inner else None


def _get_final_select(parsed: exp.Expression) -> exp.Select | None:
    """Get the final (outermost, non-CTE) SELECT."""
    if isinstance(parsed, exp.Select):
        return parsed
    # WITH ... SELECT — the main body is the last Select not inside a CTE
    # sqlglot represents WITH as a Select with ctes attached
    # The parsed node itself is the final select for WITH queries
    if hasattr(parsed, 'expressions'):
        return parsed
    return None


# ---------------------------------------------------------------------------
# Core lineage extraction
# ---------------------------------------------------------------------------

def _build_cte_to_model_map(
    cte_defs: dict[str, exp.CTE],
    depends_on: list[str],
) -> dict[str, str]:
    """
    Map CTE names to upstream model unique_ids.

    Handles two patterns:
    1. Direct: `with orders as (select * from SCHEMA.stg_orders)`
       -> ORDERS maps to model.commerce_analytics.stg_orders
    2. Transitive: `with source as (select * from SCHEMA.ORDERS), renamed as (select ... from source)`
       -> SOURCE maps to source.commerce_analytics.tpch.ORDERS
       -> RENAMED also transitively maps to the same source (for SELECT * cases)
    """
    dep_lookup = {}
    for dep_id in depends_on:
        dep_lookup[short_name(dep_id).upper()] = dep_id

    cte_to_model = {}
    # Also track CTE-to-CTE references for transitive resolution
    cte_to_cte = {}  # CTE_NAME -> referenced CTE_NAME (when FROM is another CTE)

    for cte_name, cte_node in cte_defs.items():
        select = _get_cte_select(cte_node)
        if not select:
            continue
        from_clause = select.find(exp.From)
        if from_clause:
            for table in from_clause.find_all(exp.Table):
                table_name = table.name.upper()
                if table_name in dep_lookup:
                    cte_to_model[cte_name] = dep_lookup[table_name]
                elif table_name in cte_defs:
                    cte_to_cte[cte_name] = table_name
                break

    # Transitively resolve CTE-to-CTE chains to models
    for cte_name, ref_cte in cte_to_cte.items():
        visited = {cte_name}
        current = ref_cte
        while current and current not in visited:
            if current in cte_to_model:
                cte_to_model[cte_name] = cte_to_model[current]
                break
            visited.add(current)
            current = cte_to_cte.get(current)

    return cte_to_model


def _resolve_table_alias_to_model(
    alias: str,
    join_tables: dict[str, str],
    cte_to_model: dict[str, str],
) -> str | None:
    """
    Resolve a table alias (e.g. 'O') used in a column reference to a model UID.
    alias -> join_tables gives CTE name -> cte_to_model gives model UID.
    """
    cte_name = join_tables.get(alias)
    if cte_name:
        return cte_to_model.get(cte_name)
    return None


def extract_column_lineage_for_model(
    unique_id: str,
    compiled_sql: str,
    depends_on: list[str],
    catalog_columns: dict[str, list[str]],
) -> dict[str, list[tuple[str, str]]]:
    """
    For a single model, return:
        {OUTPUT_COLUMN: [(upstream_model_uid, upstream_column), ...]}
    """
    lineage = defaultdict(list)

    if not compiled_sql or not compiled_sql.strip():
        return dict(lineage)

    try:
        parsed = sqlglot.parse_one(compiled_sql, read="snowflake")
    except sqlglot.errors.ParseError:
        return dict(lineage)

    cte_defs = _get_cte_definitions(parsed)
    cte_to_model = _build_cte_to_model_map(cte_defs, depends_on)

    my_columns = catalog_columns.get(unique_id, [])

    # Find the final SELECT's FROM target
    # All our models end with `select * from <final_cte>`
    final_select = _get_final_select(parsed)
    if not final_select:
        return dict(lineage)

    is_star = any(isinstance(e, exp.Star) for e in final_select.expressions)

    if is_star:
        # Find what the final SELECT * references
        from_clause = final_select.find(exp.From)
        if not from_clause:
            return dict(lineage)
        first_table = from_clause.find(exp.Table)
        if not first_table:
            return dict(lineage)

        final_cte_name = first_table.name.upper()
        _trace_through_cte(
            final_cte_name, my_columns, cte_defs,
            cte_to_model, catalog_columns, lineage,
        )
    else:
        # Final SELECT has explicit columns (shouldn't happen in our project but handle it)
        join_tables = _get_from_and_join_tables(final_select)
        _extract_explicit_select_lineage(
            final_select, join_tables, cte_to_model, lineage,
        )

    return dict(lineage)


def _trace_through_cte(
    cte_name: str,
    output_columns: list[str],
    cte_defs: dict[str, exp.CTE],
    cte_to_model: dict[str, str],
    catalog_columns: dict[str, list[str]],
    lineage: dict[str, list[tuple[str, str]]],
):
    """
    Trace SELECT * FROM <cte_name> — resolve each output column
    back to its upstream model + column.
    """
    # If this CTE directly maps to a model (e.g. `with orders as (select * from stg_orders)`)
    # and the CTE is SELECT *, then columns pass through 1:1
    if cte_name in cte_to_model:
        cte_node = cte_defs.get(cte_name)
        if cte_node:
            select = _get_cte_select(cte_node)
            if select and any(isinstance(e, exp.Star) for e in select.expressions):
                # Direct passthrough: output col = upstream col
                model_uid = cte_to_model[cte_name]
                for col in output_columns:
                    lineage[col].append((model_uid, col))
                return

    # Find the CTE definition
    cte_node = cte_defs.get(cte_name)
    if not cte_node:
        # Might be a direct table reference
        model_uid = cte_to_model.get(cte_name)
        if model_uid:
            for col in output_columns:
                lineage[col].append((model_uid, col))
        return

    select = _get_cte_select(cte_node)
    if not select:
        return

    is_star = any(isinstance(e, exp.Star) for e in select.expressions)
    if is_star:
        # This CTE is also SELECT * — recurse to its FROM
        from_clause = select.find(exp.From)
        if from_clause:
            first_table = from_clause.find(exp.Table)
            if first_table:
                inner_name = first_table.name.upper()
                _trace_through_cte(
                    inner_name, output_columns, cte_defs,
                    cte_to_model, catalog_columns, lineage,
                )
        return

    # CTE has explicit columns — get the JOIN table alias map for this CTE
    join_tables = _get_from_and_join_tables(select)

    # Build column map: OUTPUT_COL -> [(table_alias, source_col), ...]
    col_map = {}
    for select_expr in select.expressions:
        out_col = _get_output_column_name(select_expr)
        if not out_col:
            continue
        refs = _extract_column_refs(select_expr)
        col_map[out_col] = refs

    # Determine default model for unqualified column refs
    # (when there's a single FROM table with no JOINs, e.g. staging models)
    default_model_uid = None
    from_tables = list(join_tables.values())
    unique_ctes = list(set(from_tables))
    if len(unique_ctes) == 1:
        default_model_uid = cte_to_model.get(unique_ctes[0])

    # Resolve each output column
    for col in output_columns:
        if col not in col_map:
            continue
        for table_alias, source_col in col_map[col]:
            if table_alias:
                model_uid = _resolve_table_alias_to_model(
                    table_alias, join_tables, cte_to_model,
                )
                if model_uid:
                    lineage[col].append((model_uid, source_col))
            elif default_model_uid:
                # Unqualified column with single FROM — attribute to that table
                lineage[col].append((default_model_uid, source_col))


def _extract_explicit_select_lineage(
    select: exp.Select,
    join_tables: dict[str, str],
    cte_to_model: dict[str, str],
    lineage: dict[str, list[tuple[str, str]]],
):
    """Handle a SELECT with explicit column expressions (not SELECT *)."""
    for select_expr in select.expressions:
        out_col = _get_output_column_name(select_expr)
        if not out_col:
            continue
        refs = _extract_column_refs(select_expr)
        for table_alias, source_col in refs:
            if table_alias:
                model_uid = _resolve_table_alias_to_model(
                    table_alias, join_tables, cte_to_model,
                )
                if model_uid:
                    lineage[out_col].append((model_uid, source_col))


def _get_output_column_name(select_expr: exp.Expression) -> str | None:
    """Get the output column name from a SELECT expression."""
    if hasattr(select_expr, "alias") and select_expr.alias:
        return select_expr.alias.upper()
    if isinstance(select_expr, exp.Column):
        return select_expr.name.upper()
    return None


def _extract_column_refs(expression: exp.Expression) -> list[tuple[str | None, str]]:
    """Extract all (table_alias, column_name) references from an expression."""
    refs = []
    for col in expression.find_all(exp.Column):
        table_alias = col.table.upper() if col.table else None
        col_name = col.name.upper()
        refs.append((table_alias, col_name))
    return refs


# ---------------------------------------------------------------------------
# Full project lineage
# ---------------------------------------------------------------------------

def build_full_lineage(target_dir: str) -> dict:
    """
    Build complete column-level lineage for the entire dbt project.

    Returns:
    {
        "nodes": {
            unique_id: {
                "name": "stg_orders",
                "layer": "staging" | "intermediate" | "mart" | "source",
                "columns": ["ORDER_KEY", ...],
                "column_lineage": {
                    "ORDER_KEY": [
                        {"upstream_model": "source.tpch.ORDERS", "upstream_column": "O_ORDERKEY"},
                        ...
                    ]
                }
            }
        },
        "model_edges": [(parent_uid, child_uid), ...],
        "column_edges": [(src_uid, src_col, tgt_uid, tgt_col), ...]
    }
    """
    manifest = load_manifest(target_dir)
    catalog = load_catalog(target_dir)
    catalog_cols = get_catalog_columns(catalog)

    models = get_models(manifest)
    sources = get_sources(manifest)

    nodes = {}
    all_column_edges = []

    # Add source nodes
    for uid, source in sources.items():
        name = source["name"]
        columns = catalog_cols.get(uid, [])
        nodes[uid] = {
            "name": name,
            "layer": "source",
            "columns": columns,
            "column_lineage": {},
        }

    # Add model nodes and compute column lineage
    for uid, model in models.items():
        name = model["name"]
        layer = _classify_layer(name)
        columns = catalog_cols.get(uid, [])
        depends_on = model.get("depends_on", {}).get("nodes", [])
        compiled_sql = model.get("compiled_code", "")

        col_lineage = extract_column_lineage_for_model(
            uid, compiled_sql, depends_on, catalog_cols
        )

        structured_lineage = {}
        for col, upstreams in col_lineage.items():
            structured_lineage[col] = [
                {"upstream_model": m, "upstream_column": c}
                for m, c in upstreams
            ]
            for m, c in upstreams:
                all_column_edges.append((m, c, uid, col))

        nodes[uid] = {
            "name": name,
            "layer": layer,
            "columns": columns,
            "column_lineage": structured_lineage,
        }

    # Model-level edges from parent_map
    model_edges = []
    for child, parents in manifest.get("parent_map", {}).items():
        for parent in parents:
            if parent in nodes and child in nodes:
                model_edges.append((parent, child))

    return {
        "nodes": nodes,
        "model_edges": model_edges,
        "column_edges": all_column_edges,
    }


def _classify_layer(model_name: str) -> str:
    if model_name.startswith("stg_"):
        return "staging"
    elif model_name.startswith("int_"):
        return "intermediate"
    elif model_name.startswith("mart_"):
        return "mart"
    return "other"


# ---------------------------------------------------------------------------
# Tracing utilities
# ---------------------------------------------------------------------------

def trace_column_upstream(
    lineage_data: dict,
    model_uid: str,
    column_name: str,
) -> list[list[dict]]:
    """
    Recursively trace a column upstream to its source(s).
    Returns a list of paths, where each path is a list of steps:
        [{"model": uid, "model_name": name, "column": col, "layer": layer}, ...]
    """
    paths = []
    _trace_upstream_recursive(lineage_data, model_uid, column_name, [], paths, set())
    return paths


def _trace_upstream_recursive(
    lineage_data: dict,
    model_uid: str,
    column_name: str,
    current_path: list[dict],
    all_paths: list[list[dict]],
    visited: set,
):
    node = lineage_data["nodes"].get(model_uid)
    if not node:
        return

    step = {
        "model": model_uid,
        "model_name": node["name"],
        "column": column_name,
        "layer": node["layer"],
    }
    current_path = current_path + [step]

    visit_key = (model_uid, column_name)
    if visit_key in visited:
        all_paths.append(current_path)
        return
    visited = visited | {visit_key}

    col_lineage = node.get("column_lineage", {})
    upstreams = col_lineage.get(column_name, [])

    if not upstreams:
        all_paths.append(current_path)
        return

    for upstream in upstreams:
        _trace_upstream_recursive(
            lineage_data,
            upstream["upstream_model"],
            upstream["upstream_column"],
            current_path,
            all_paths,
            visited,
        )


def trace_column_downstream(
    lineage_data: dict,
    model_uid: str,
    column_name: str,
) -> list[list[dict]]:
    """Trace a column downstream — find all models/columns that depend on it."""
    reverse_index = defaultdict(list)
    for src_uid, src_col, tgt_uid, tgt_col in lineage_data["column_edges"]:
        reverse_index[(src_uid, src_col)].append((tgt_uid, tgt_col))

    paths = []
    _trace_downstream_recursive(
        lineage_data, reverse_index, model_uid, column_name, [], paths, set()
    )
    return paths


def _trace_downstream_recursive(
    lineage_data: dict,
    reverse_index: dict,
    model_uid: str,
    column_name: str,
    current_path: list[dict],
    all_paths: list[list[dict]],
    visited: set,
):
    node = lineage_data["nodes"].get(model_uid)
    if not node:
        return

    step = {
        "model": model_uid,
        "model_name": node["name"],
        "column": column_name,
        "layer": node["layer"],
    }
    current_path = current_path + [step]

    visit_key = (model_uid, column_name)
    if visit_key in visited:
        all_paths.append(current_path)
        return
    visited = visited | {visit_key}

    downstreams = reverse_index.get((model_uid, column_name), [])
    if not downstreams:
        all_paths.append(current_path)
        return

    for ds_uid, ds_col in downstreams:
        _trace_downstream_recursive(
            lineage_data, reverse_index, ds_uid, ds_col,
            current_path, all_paths, visited,
        )


# ---------------------------------------------------------------------------
# CLI test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    target = sys.argv[1] if len(sys.argv) > 1 else "target"
    data = build_full_lineage(target)

    print(f"Nodes: {len(data['nodes'])}")
    print(f"Model edges: {len(data['model_edges'])}")
    print(f"Column edges: {len(data['column_edges'])}")
    print()

    # Show all layers
    for layer in ("staging", "intermediate", "mart"):
        print(f"\n{'='*60}")
        print(f"  {layer.upper()} LAYER")
        print(f"{'='*60}")
        for uid, node in sorted(data["nodes"].items()):
            if node["layer"] == layer and node["column_lineage"]:
                print(f"\n  {node['name']}:")
                for col, upstreams in sorted(node["column_lineage"].items()):
                    upstream_str = ", ".join(
                        f"{short_name(u['upstream_model'])}.{u['upstream_column']}"
                        for u in upstreams
                    )
                    print(f"    {col} <- {upstream_str}")

    # Trace example
    print(f"\n{'='*60}")
    print("  EXAMPLE TRACE: mart_revenue_by_segment.TOTAL_NET_REVENUE")
    print(f"{'='*60}")
    mart_uid = "model.commerce_analytics.mart_revenue_by_segment"
    paths = trace_column_upstream(data, mart_uid, "TOTAL_NET_REVENUE")
    for i, path in enumerate(paths):
        chain = " -> ".join(f"{s['model_name']}.{s['column']}" for s in path)
        print(f"  Path {i+1}: {chain}")
