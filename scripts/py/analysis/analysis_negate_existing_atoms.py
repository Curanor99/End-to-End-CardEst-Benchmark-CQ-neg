import csv
import statistics
from pathlib import Path

MEASUREMENTS_FOR_RUNS = Path("benchmark_results/postgres/negate_existing_atoms/postgres_runs_20261123_084743.csv")


def mean(values):
    return statistics.mean(values) if values else None


def median(values):
    return statistics.median(values) if values else None


def stddev(values):
    return statistics.stdev(values) if len(values) >= 2 else 0.0

errors = {}

planning_time_by_representation_and_number_negated_atoms = {}
execution_time_by_representation_and_number_negated_atoms = {}
total_time_by_representation_and_number_negated_atoms = {}

representations = []

with open(MEASUREMENTS_FOR_RUNS, "r") as measurements_file:
    reader = csv.DictReader(measurements_file)

    for row in reader:
        query_id = row["query_id"]
        representation = row["representation"]

        if row["error"] != "":
            key = (query_id, representation)
            if key not in errors:
                errors[key] = 1
            else:
                errors[key] += 1

            continue

        planning = float(row["planning_ms"])
        execution = float(row["execution_ms"])
        total = float(row["server_total_ms"])

        query_id, num_atoms = query_id.split(".")

        num_atoms = int(num_atoms)

        if representation not in representations:
            representations.append(representation)

        if representation not in planning_time_by_representation_and_number_negated_atoms:
            planning_time_by_representation_and_number_negated_atoms[representation] = {}

        if representation not in execution_time_by_representation_and_number_negated_atoms:
            execution_time_by_representation_and_number_negated_atoms[representation] = {}

        if representation not in total_time_by_representation_and_number_negated_atoms:
            total_time_by_representation_and_number_negated_atoms[representation] = {}

        if num_atoms not in planning_time_by_representation_and_number_negated_atoms[representation]:
            planning_time_by_representation_and_number_negated_atoms[representation][num_atoms] = [planning]
        else:
            planning_time_by_representation_and_number_negated_atoms[representation][num_atoms].append(planning)

        if num_atoms not in execution_time_by_representation_and_number_negated_atoms[representation]:
            execution_time_by_representation_and_number_negated_atoms[representation][num_atoms] = [execution]
        else:
            execution_time_by_representation_and_number_negated_atoms[representation][num_atoms].append(execution)

        if num_atoms not in total_time_by_representation_and_number_negated_atoms[representation]:
            total_time_by_representation_and_number_negated_atoms[representation][num_atoms] = [total]
        else:
            total_time_by_representation_and_number_negated_atoms[representation][num_atoms].append(total)

print(errors)

for representation in representations:
    print(f"\n{representation}\n")

    atoms_keys = sorted(planning_time_by_representation_and_number_negated_atoms[representation].keys())
    print(atoms_keys)

    print("\nPLANNING\n")
    for num_atoms in atoms_keys:
        mean_for_atoms = median(planning_time_by_representation_and_number_negated_atoms[representation][num_atoms])
        stddev_for_atoms = stddev(planning_time_by_representation_and_number_negated_atoms[representation][num_atoms])
        print(f"({num_atoms}, {mean_for_atoms})")

    print("\nEXECUTION\n")
    for num_atoms in atoms_keys:
        mean_for_atoms = median(execution_time_by_representation_and_number_negated_atoms[representation][num_atoms])
        stddev_for_atoms = stddev(execution_time_by_representation_and_number_negated_atoms[representation][num_atoms])
        print(f"({num_atoms}, {mean_for_atoms})")

    print("\nTOTAL\n")
    for num_atoms in atoms_keys:
        mean_for_atoms = median(total_time_by_representation_and_number_negated_atoms[representation][num_atoms])
        stddev_for_atoms = stddev(total_time_by_representation_and_number_negated_atoms[representation][num_atoms])
        print(f"({num_atoms}, {mean_for_atoms})")

