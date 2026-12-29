
import csv
import statistics
from collections import defaultdict
from pathlib import Path

MEASUREMENTS_FILE = Path("benchmark_results/postgres/added_negation/postgres_runs_20261122_102926.csv")

METRICS = ("planning_ms", "execution_ms", "server_total_ms")

measurements = defaultdict(lambda: defaultdict(list))
errors_for_queries = defaultdict(int)
total_runs_for_queries = defaultdict(int)

with MEASUREMENTS_FILE.open(newline="") as file:
    reader = csv.DictReader(file)

    for row in reader:
        query_id = row["query_id"].strip()
        total_runs_for_queries[query_id] += 1

        if row["error"].strip():
            errors_for_queries[query_id] += 1
            continue

        for metric in METRICS:
            measurements[query_id][metric].append(float(row[metric]))


per_query = {}

for query_id, metric_values in measurements.items():
    per_query[query_id] = {
        metric: statistics.median(values)
        for metric, values in metric_values.items()
        if values
    }


grouped = defaultdict(lambda: defaultdict(list))

for query_id, metric_values in per_query.items():
    _, atom_count = query_id.rsplit(".", 1)
    atom_count = int(atom_count)

    for metric, value in metric_values.items():
        grouped[atom_count][metric].append(value)


def get_quantiles(values):
    if len(values) < 2:
        value = values[0]
        return value, value, value

    q25, q75 = statistics.quantiles(
        values, n=4, method="inclusive"
    )[0], statistics.quantiles(
        values, n=4, method="inclusive"
    )[2]

    return q25, statistics.median(values), q75


def print_coordinates(metric):
    for atom_count in sorted(grouped):
        values = grouped[atom_count][metric]
        q25, median, q75 = get_quantiles(values)

        lower_error = median - q25
        upper_error = q75 - median

        print(
            f"({atom_count}, {median:.6f}) "
            f"+= (0, {upper_error:.6f}) "
            f"-= (0, {lower_error:.6f})"
        )


print("FAILED EXECUTIONS")
for query_id in sorted(errors_for_queries):
    print(
        f"{query_id}: {errors_for_queries[query_id]} "
        f"failed out of {total_runs_for_queries[query_id]} runs"
    )


for metric, heading in (
        ("planning_ms", "PLANNING"),
        ("execution_ms", "EXECUTION"),
        ("server_total_ms", "TOTAL"),
):
    print(f"\n{heading}\n")
    print_coordinates(metric)
