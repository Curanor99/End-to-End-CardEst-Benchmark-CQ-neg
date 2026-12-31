import json
from collections import defaultdict
from pathlib import Path


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

INPUT_FILE = Path(
    "benchmark_results/postgres/negate_existing_atoms/"
    "postgres_plans_20261123_084743.jsonl"
)

OUTPUT_DIR = Path("plan_analysis/postgres")

REPRESENTATION_ORDER = [
    "NOT_EXISTS",
    "NOT_IN",
    "LEFT_JOIN",
    "EXCEPT",
]

# Categories shown in the first table.
CATEGORY_ORDER = [
    "ANTI_JOIN",
    "SEMI_JOIN",
    "OUTER_JOIN",
    "INNER_JOIN",
    "SET_OPERATION",
    "AGGREGATION",
    "SORT",
]

# Operators shown in the second table.
# Scan operators and auxiliary operators are omitted to
# keep the table focused on the implementation of negation.
OPERATOR_ORDER = [
    "Hash Join",
    "Merge Join",
    "Nested Loop",
    "Unique",
    "SetOp",
    "Sort",
]


# ---------------------------------------------------------
# LaTeX formatting
# ---------------------------------------------------------

def latex_escape(value):
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }

    return "".join(
        replacements.get(char, char)
        for char in str(value)
    )


def latex_percentage(value):
    return f"{value:.2f}\\%"


# ---------------------------------------------------------
# Operator classification
# ---------------------------------------------------------

def classify_operator(node):

    node_type = node.get("Node Type", "Unknown")
    join_type = node.get("Join Type", "").lower()

    categories = []

    if join_type == "anti":
        categories.append("ANTI_JOIN")
    elif join_type == "semi":
        categories.append("SEMI_JOIN")
    elif join_type in ("left", "right", "full"):
        categories.append("OUTER_JOIN")
    elif join_type == "inner":
        categories.append("INNER_JOIN")

    if node_type == "SetOp":
        categories.append("SET_OPERATION")

    if node_type in ("Aggregate", "Group"):
        categories.append("AGGREGATION")

    if node_type == "Sort":
        categories.append("SORT")

    return categories


# ---------------------------------------------------------
# Extract plan nodes recursively
# ---------------------------------------------------------

def extract_nodes(plan):

    nodes = []

    node = {
        "node_type": plan.get("Node Type", "Unknown"),
        "join_type": plan.get("Join Type", ""),
        "categories": classify_operator(plan),
    }

    nodes.append(node)

    for child in plan.get("Plans", []):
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

            if query_id.endswith(".0"):
                continue

            plan = record.get("plan", {}).get("Plan")

            if not plan:
                print(
                    f"Skipping line {line_number}: "
                    "No PostgreSQL Plan found."
                )
                continue

            plans.append({
                "query_id": query_id,
                "representation": str(
                    record.get("representation", "unknown")
                ),
                "nodes": extract_nodes(plan),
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

        categories = set()
        operators = set()

        for run in runs:
            for node in run["nodes"]:

                operators.add(node["node_type"])

                for category in node["categories"]:
                    categories.add(category)

        query_details.append({
            "query_id": query_id,
            "representation": representation,
            "categories": categories,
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
# Write concise category table
# ---------------------------------------------------------

def write_category_table(frequencies, output_dir):

    path = output_dir / "table_operator_categories.tex"

    with open(path, "w", encoding="utf-8") as file:

        for representation in REPRESENTATION_ORDER:

            if representation not in frequencies:
                continue

            row = [latex_escape(representation)]

            for category in CATEGORY_ORDER:

                value = frequencies[representation].get(category)

                if value is None:
                    row.append("--")
                else:
                    row.append(
                        latex_percentage(value["percentage"])
                    )

            file.write(" & ".join(row) + r" \\" + "\n")

    print(f"Written: {path}")


# ---------------------------------------------------------
# Write concise individual operator table
# ---------------------------------------------------------

def write_operator_table(frequencies, output_dir):

    path = output_dir / "table_individual_operators.tex"

    with open(path, "w", encoding="utf-8") as file:

        for representation in REPRESENTATION_ORDER:

            if representation not in frequencies:
                continue

            row = [latex_escape(representation)]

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

    category_frequencies = calculate_frequencies(
        query_details,
        "categories",
        CATEGORY_ORDER,
    )

    operator_frequencies = calculate_frequencies(
        query_details,
        "operators",
        OPERATOR_ORDER,
    )

    write_category_table(
        category_frequencies,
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
