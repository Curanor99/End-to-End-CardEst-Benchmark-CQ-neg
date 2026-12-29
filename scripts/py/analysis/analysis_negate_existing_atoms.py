
import csv
import statistics
from collections import defaultdict
from pathlib import Path

MEASUREMENTS_FILE = Path("benchmark_results/postgres/negate_existing_atoms/postgres_runs_20261123_084743.csv")

METRICS = (
    "planning_ms",
    "execution_ms",
    "server_total_ms",
)

# Expected number of measured executions per query and representation.
EXPECTED_RUNS = 3

# Reference representation for paired comparisons.
REFERENCE_REPRESENTATION = "NOT_EXISTS"


# Store successful measurements by query and representation.
measurements = defaultdict(
    lambda: defaultdict(lambda: defaultdict(list))
)

# Count all and failed executions.
total_runs = defaultdict(int)
failed_runs = defaultdict(int)

# Keep track of all representations and query IDs.
representations = set()
query_ids = set()


with MEASUREMENTS_FILE.open(newline="") as measurements_file:
    reader = csv.DictReader(measurements_file)

    for row in reader:
        query_id = row["query_id"].strip()
        representation = row["representation"].strip()

        representations.add(representation)
        query_ids.add(query_id)

        key = (query_id, representation)
        total_runs[key] += 1

        if row["error"].strip():
            failed_runs[key] += 1
            continue

        for metric in METRICS:
            measurements[query_id][representation][metric].append(
                float(row[metric])
            )


# Calculate the median for each individual query.
query_level_medians = defaultdict(dict)

for query_id, representation_data in measurements.items():
    for representation, metric_data in representation_data.items():
        query_level_medians[query_id][representation] = {
            metric: statistics.median(values)
            for metric, values in metric_data.items()
            if values
        }


# Group query-level medians by representation and negation level.
grouped = defaultdict(
    lambda: defaultdict(lambda: defaultdict(list))
)

for query_id, representation_data in query_level_medians.items():
    family_id, atom_count = query_id.rsplit(".", 1)
    atom_count = int(atom_count)

    for representation, metric_data in representation_data.items():
        for metric, value in metric_data.items():
            grouped[representation][atom_count][metric].append(value)


def quartiles(values):
    """Return Q25, median and Q75 using the inclusive method."""
    if not values:
        return None, None, None

    q25, median_value, q75 = statistics.quantiles(
        values,
        n=4,
        method="inclusive"
    )

    return q25, median_value, q75


# ---------------------------------------------------------
# 1. Report failed and incomplete executions
# ---------------------------------------------------------

print("FAILED EXECUTIONS")

for (query_id, representation), count in sorted(failed_runs.items()):
    print(
        f"{query_id} | {representation}: "
        f"{count} failed out of {total_runs[(query_id, representation)]}"
    )


print("\nINCOMPLETE QUERY EXECUTIONS")

for (query_id, representation), count in sorted(total_runs.items()):
    if count != EXPECTED_RUNS:
        print(
            f"{query_id} | {representation}: "
            f"{count} runs recorded, expected {EXPECTED_RUNS}"
        )


# ---------------------------------------------------------
# 2. Report medians and IQRs for each representation
# ---------------------------------------------------------

for representation in sorted(representations):
    print("\n" + "=" * 70)
    print(f"REPRESENTATION: {representation}")
    print("=" * 70)

    if representation not in grouped:
        print("No successful measurements.")
        continue

    for metric in METRICS:
        print(f"\n% {metric.upper()}")
        print("\\addplot+ coordinates {")

        for atom_count in sorted(grouped[representation]):
            values = grouped[representation][atom_count][metric]

            if not values:
                continue

            q25, median_value, q75 = quartiles(values)

            lower_error = median_value - q25
            upper_error = q75 - median_value

            print(
                f"    ({atom_count}, {median_value:.6f}) "
                f"+= (0, {upper_error:.6f}) "
                f"-= (0, {lower_error:.6f})"
            )

        print("};")


# ---------------------------------------------------------
# 3. Paired comparisons against NOT EXISTS
# ---------------------------------------------------------

print("\n" + "=" * 70)
print("PAIRED COMPARISONS AGAINST NOT EXISTS")
print("=" * 70)

if REFERENCE_REPRESENTATION not in representations:
    print(
        f"Reference representation "
        f"{REFERENCE_REPRESENTATION!r} not found."
    )
else:
    for representation in sorted(representations):
        if representation == REFERENCE_REPRESENTATION:
            continue

        print(f"\n{representation} vs. {REFERENCE_REPRESENTATION}")

        for atom_count in sorted(
                grouped[representation].keys()
        ):
            changes = {
                metric: []
                for metric in METRICS
            }

            paired_queries = 0

            for query_id, representation_data in query_level_medians.items():
                family_id, variant = query_id.rsplit(".", 1)

                if int(variant) != atom_count:
                    continue

                if representation not in representation_data:
                    continue

                if REFERENCE_REPRESENTATION not in representation_data:
                    continue

                paired_queries += 1

                for metric in METRICS:
                    if (
                            metric not in representation_data[representation]
                            or metric not in representation_data[
                        REFERENCE_REPRESENTATION
                    ]
                    ):
                        continue

                    reference_time = representation_data[
                        REFERENCE_REPRESENTATION
                    ][metric]

                    comparison_time = representation_data[
                        representation
                    ][metric]

                    if reference_time > 0:
                        change = (
                                (comparison_time - reference_time)
                                / reference_time
                                * 100
                        )
                        changes[metric].append(change)

            print(
                f"\n{atom_count} negated atoms "
                f"({paired_queries} paired queries)"
            )

            for metric, values in changes.items():
                if values:
                    print(
                        f"  {metric}: "
                        f"median change = "
                        f"{statistics.median(values):+.2f}%"
                    )
