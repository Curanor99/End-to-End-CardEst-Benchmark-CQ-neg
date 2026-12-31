
import json
from collections import defaultdict
from pathlib import Path


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

INPUT_FILE = Path(
    "benchmark_results/duckdb/negate_existing_atoms/"
    "duckdb_plans_20261212_072044.jsonl"
)

OUTPUT_DIR = Path("plan_analysis/duckdb")

REPRESENTATION_ORDER = [
    "NOT_EXISTS",
    "NOT_IN",
    "LEFT_JOIN",
    "EXCEPT",
]

# Join types shown in the first table.
JOIN_TYPE_ORDER = [
    "ANTI_JOIN",
    "MARK_JOIN",
    "SEMI_JOIN",
    "INNER_JOIN",
]

# Physical operators shown in the second table.
# TABLE_SCAN, RESULT_COLLECTOR and UNGROUPED_AGGREGATE
# are omitted because they are common to the workload.
OPERATOR_ORDER = [
    "HASH_GROUP_BY",
    "PROJECTION",
    "FILTER",
    "CTE",
    "CTE_SCAN",
]


# ---------------------------------------------------------
# LaTeX formatting
# ---------------------------------------------------------

def latex_percentage(value):
    return f"{value:.2f}\\%"


# ---------------------------------------------------------
# Operator classification
# ---------------------------------------------------------

def classify_join_type(node):

    extra_info = node.get("extra_info", {})

    join_type = str(
        extra_info.get("Join Type", "")
    ).upper()

    if "ANTI" in join_type:
        return "ANTI_JOIN"

    if "MARK" in join_type:
        return "MARK_JOIN"

    if "SEMI" in join_type:
        return "SEMI_JOIN"

    if join_type == "INNER":
        return "INNER_JOIN"

    return None


# ---------------------------------------------------------
# Extract plan nodes recursively
# ---------------------------------------------------------

def extract_nodes(plan):

    nodes = []

    node_type = plan.get("type", "UNKNOWN").upper()

    node = {
        "node_type": node_type,
        "join_category": classify_join_type(plan),
    }

    nodes.append(node)

    for child in plan.get("children", []):
        nodes.extend(extract_nodes(child))

    return nodes


# ---------------------------------------------------------
# Read input file
# ---------------------------------------------------------

def read_plans(input_file):

    plans = []

    with open(input_file, "r", encoding="utf-8") as file:

        for line_number, line in enumerate(file, start=1):

            if not line.strip():
                continue

            try:
                record = json.loads(line)

            except json.JSONDecodeError as error:
                print(
                    f"Skipping invalid JSON at line {line_number}: "
                    f"{error}"
                )
                continue

            query_id = str(record.get("query_id", "unknown"))

            # Exclude queries without negated atoms.
            if query_id.endswith(".0"):
                continue

            plan = record.get("plan", {})

            operators = plan.get("operator", [])

            if not operators:
                print(
                    f"Skipping line {line_number}: "
                    "No DuckDB operators found."
                )
                continue

            nodes = []

            for operator in operators:
                nodes.extend(extract_nodes(operator))

            plans.append({
                "query_id": query_id,
                "representation": str(
                    record.get("representation", "unknown")
                ),
                "nodes": nodes,
            })

    return plans


# ---------------------------------------------------------
# Aggregate repeated runs per query
# ---------------------------------------------------------

def aggregate_plans(plans):

    grouped = defaultdict(list)

    for plan in plans:
        key = (
            plan["representation"],
            plan["query_id"],
        )

        grouped[key].append(plan)

    query_details = []

    for (representation, query_id), runs in grouped.items():

        join_categories = set()
        operators = set()

        for run in runs:

            for node in run["nodes"]:

                operators.add(node["node_type"])

                if node["join_category"]:
                    join_categories.add(node["join_category"])

        query_details.append({
            "query_id": query_id,
            "representation": representation,
            "join_categories": join_categories,
            "operators": operators,
            "runs": len(runs),
        })

    return query_details


# ---------------------------------------------------------
# Calculate frequencies
# ---------------------------------------------------------

def calculate_frequencies(query_details, field, items):

    groups = defaultdict(list)

    for query in query_details:
        groups[query["representation"]].append(query)

    results = {}

    for representation, queries in groups.items():

        total = len(queries)
        results[representation] = {}

        for item in items:

            count = sum(
                item in query[field]
                for query in queries
            )

            percentage = (
                100 * count / total if total else 0
            )

            results[representation][item] = {
                "count": count,
                "total": total,
                "percentage": percentage,
            }

    return results


# ---------------------------------------------------------
# Write join-type table
# ---------------------------------------------------------

def write_join_type_table(frequencies, output_dir):

    path = output_dir / "table_join_types.tex"

    with open(path, "w", encoding="utf-8") as file:

        for representation in REPRESENTATION_ORDER:

            if representation not in frequencies:
                continue

            row = [
                r"\texttt{" + representation + "}"
            ]

            for join_type in JOIN_TYPE_ORDER:

                value = frequencies[representation].get(join_type)

                if value is None:
                    row.append("--")
                else:
                    row.append(
                        latex_percentage(value["percentage"])
                    )

            file.write(" & ".join(row) + r" \\" + "\n")

    print(f"Written: {path}")


# ---------------------------------------------------------
# Write physical-operator table
# ---------------------------------------------------------

def write_operator_table(frequencies, output_dir):

    path = output_dir / "table_physical_operators.tex"

    with open(path, "w", encoding="utf-8") as file:

        for representation in REPRESENTATION_ORDER:

            if representation not in frequencies:
                continue

            row = [
                r"\texttt{" + representation + "}"
            ]

            for operator in OPERATOR_ORDER:

                value = frequencies[representation].get(operator)

                if value is None:
                    row.append("--")
                else:
                    row.append(
                        latex_percentage(value["percentage"])
                    )

            file.write(" & ".join(row) + r" \\" + "\n")

    print(f"Written: {path}")


# ---------------------------------------------------------
# Main
# ---------------------------------------------------------

def main():

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    plans = read_plans(INPUT_FILE)

    if not plans:
        print("No valid execution plans found.")
        return

    query_details = aggregate_plans(plans)

    join_frequencies = calculate_frequencies(
        query_details,
        "join_categories",
        JOIN_TYPE_ORDER,
    )

    operator_frequencies = calculate_frequencies(
        query_details,
        "operators",
        OPERATOR_ORDER,
    )

    write_join_type_table(
        join_frequencies,
        OUTPUT_DIR,
    )

    write_operator_table(
        operator_frequencies,
        OUTPUT_DIR,
    )

    print()
    print(f"Input plans: {len(plans)}")
    print(f"Unique query/representation pairs: {len(query_details)}")
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
