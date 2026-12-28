import csv
import statistics
from pathlib import Path

MEASUREMENTS_FOR_RUNS = Path("benchmark_results/duckdb/negate_central_atom/duckdb_runs_20261210_121927.csv")


def mean(values):
    return statistics.mean(values) if values else None


def median(values):
    return statistics.median(values) if values else None


def stddev(values):
    return statistics.stdev(values) if len(values) >= 2 else 0.0

errors_for_queries = {}

planning_time_original = {}
execution_time_original = {}
total_time_original = {}

planning_time_modified = {}
execution_time_modified = {}
total_time_modified = {}

with open(MEASUREMENTS_FOR_RUNS, "r") as measurements_file:
    reader = csv.DictReader(measurements_file)

    for row in reader:
        query_id = row["query_id"]

        if row["error"] != "":
            if query_id not in errors_for_queries:
                errors_for_queries[query_id] = 1
            else:
                errors_for_queries[query_id] += 1

            continue

        planning = float(row["planning_ms"])
        execution = float(row["execution_ms"])
        total = float(row["server_total_ms"])

        if query_id.endswith(".0"):
            query_id = int(query_id[:-2])

            if query_id not in planning_time_original:
                planning_time_original[query_id] = [planning]
            else:
                planning_time_original[query_id].append(planning)

            if query_id not in execution_time_original:
                execution_time_original[query_id] = [execution]
            else:
                execution_time_original[query_id].append(execution)

            if query_id not in total_time_original:
                total_time_original[query_id] = [total]
            else:
                total_time_original[query_id].append(total)
        else:
            query_id = int(query_id[:-2])

            if query_id not in planning_time_modified:
                planning_time_modified[query_id] = [planning]
            else:
                planning_time_modified[query_id].append(planning)

            if query_id not in execution_time_modified:
                execution_time_modified[query_id] = [execution]
            else:
                execution_time_modified[query_id].append(execution)

            if query_id not in total_time_modified:
                total_time_modified[query_id] = [total]
            else:
                total_time_modified[query_id].append(total)

print(errors_for_queries)

query_ids_common = sorted([int(query_id) for query_id in list(
    set(planning_time_modified.keys()) &
    set(planning_time_original.keys())
)])

print(query_ids_common)

print("\nPLANNING\n")
print("\nORIGINAL\n")
for query_id in query_ids_common:
    mean_query = mean(planning_time_original[query_id])
    stddev_query = stddev(planning_time_original[query_id])
    print(f"({query_id}, {mean_query}) +- ({stddev_query}, {stddev_query})")

print("\nMODIFIED\n")
for query_id in query_ids_common:
    mean_query = mean(planning_time_modified[query_id])
    stddev_query = stddev(planning_time_modified[query_id])
    print(f"({query_id}, {mean_query}) +- ({stddev_query}, {stddev_query})")

print("\nEXECUTION\n")
print("\nORIGINAL\n")
for query_id in query_ids_common:
    mean_query = mean(execution_time_original[query_id])
    stddev_query = stddev(execution_time_original[query_id])
    print(f"({query_id}, {mean_query}) +- ({stddev_query}, {stddev_query})")

print("\nMODIFIED\n")
for query_id in query_ids_common:
    mean_query = mean(execution_time_modified[query_id])
    stddev_query = stddev(execution_time_modified[query_id])
    print(f"({query_id}, {mean_query}) +- ({stddev_query}, {stddev_query})")

print("\nTOTAL\n")
print("\nORIGINAL\n")
for query_id in query_ids_common:
    mean_query = mean(total_time_original[query_id])
    stddev_query = stddev(total_time_original[query_id])
    print(f"({query_id}, {mean_query}) +- ({stddev_query}, {stddev_query})")

print("\nMODIFIED\n")
for query_id in query_ids_common:
    mean_query = mean(total_time_modified[query_id])
    stddev_query = stddev(total_time_modified[query_id])
    print(f"({query_id}, {mean_query}) +- ({stddev_query}, {stddev_query})")

