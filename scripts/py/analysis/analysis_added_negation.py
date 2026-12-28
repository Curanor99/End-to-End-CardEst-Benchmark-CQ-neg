import csv
import statistics
from pathlib import Path

MEASUREMENTS_FOR_RUNS = Path("benchmark_results/duckdb/added_negation/duckdb_runs_20261211_093128.csv")


def mean(values):
    return statistics.mean(values) if values else None


def median(values):
    return statistics.median(values) if values else None


def stddev(values):
    return statistics.stdev(values) if len(values) >= 2 else 0.0

errors_for_queries = {}

planning_time_by_number_negated_atoms = {}
execution_time_by_number_negated_atoms = {}
total_time_by_number_negated_atoms = {}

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

        query_id, num_atoms = query_id.split(".")

        num_atoms = int(num_atoms)

        if num_atoms not in planning_time_by_number_negated_atoms:
            planning_time_by_number_negated_atoms[num_atoms] = [planning]
        else:
            planning_time_by_number_negated_atoms[num_atoms].append(planning)

        if num_atoms not in execution_time_by_number_negated_atoms:
            execution_time_by_number_negated_atoms[num_atoms] = [execution]
        else:
            execution_time_by_number_negated_atoms[num_atoms].append(execution)

        if num_atoms not in total_time_by_number_negated_atoms:
            total_time_by_number_negated_atoms[num_atoms] = [total]
        else:
            total_time_by_number_negated_atoms[num_atoms].append(total)

print(errors_for_queries)

atoms_keys = sorted(planning_time_by_number_negated_atoms.keys())

print(atoms_keys)

print("\nPLANNING\n")
for num_atoms in atoms_keys:
    mean_for_atoms = median(planning_time_by_number_negated_atoms[num_atoms])
    stddev_for_atoms = stddev(planning_time_by_number_negated_atoms[num_atoms])
    print(f"({num_atoms}, {mean_for_atoms})")

print("\nEXECUTION\n")
for num_atoms in atoms_keys:
    mean_for_atoms = median(execution_time_by_number_negated_atoms[num_atoms])
    stddev_for_atoms = stddev(execution_time_by_number_negated_atoms[num_atoms])
    print(f"({num_atoms}, {mean_for_atoms})")

print("\nTOTAL\n")
for num_atoms in atoms_keys:
    mean_for_atoms = median(total_time_by_number_negated_atoms[num_atoms])
    stddev_for_atoms = stddev(total_time_by_number_negated_atoms[num_atoms])
    print(f"({num_atoms}, {mean_for_atoms})")

