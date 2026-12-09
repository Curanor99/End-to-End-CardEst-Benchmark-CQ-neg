import csv
import json
import random
import statistics

from collections import defaultdict
from datetime import datetime
from pathlib import Path

import duckdb


REPO_ROOT = Path(__file__).resolve().parents[3]
DATABASE_FILE = REPO_ROOT / "benchmark_results" / "duckdb" / "benchmark.duckdb"

RANDOM_SEED = 42


def ensure_duckdb_version():
    if duckdb.__version__ != "2.0.0":
        raise RuntimeError(
            f"DuckDB 2.0.0 is required, found {duckdb.__version__}"
        )


def get_connection(timeout=None):
    ensure_duckdb_version()

    if not DATABASE_FILE.exists():
        raise FileNotFoundError(
            f"DuckDB database not found at {DATABASE_FILE}. "
            "Run scripts/py/duckdb/init_database.py first."
        )

    connection = duckdb.connect(str(DATABASE_FILE))

    connection.execute("SET memory_limit = '16GB'")
    connection.execute("SET threads = 4")
    connection.execute("SET preserve_insertion_order = false")
    connection.execute("SET max_temp_directory_size = '100GB'")

    if timeout is not None:
        connection.execute(f"SET max_execution_time = {timeout}")

    connection.execute("SET enable_profiling = 'no_output'")

    connection.execute("""
        SET tracked_metrics = [
            'query.*',
            'parser.*',
            'planner.*',
            'optimizer.total_time',
            'physical_planner.*',
            'operator.*'
        ]
    """)

    return connection


def get_queries(file_path):
    queries = {}

    with open(file_path, "r", encoding="utf-8") as workload_file:
        for line_number, line in enumerate(workload_file, start=1):
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            query_id, separator, raw_query = line.partition("||")

            if not separator:
                raise ValueError(
                    f"Invalid query format in {file_path}, "
                    f"line {line_number}"
                )

            queries[query_id.strip()] = raw_query.strip().rstrip(";")

    return queries



def execute_query(connection, query):
    connection.execute(query).fetchall()
    profile = json.loads(connection.get_profiling_information())

    planner_binding_ms = profile.get("planner", {}).get("binding_time", 0) * 1000
    planner_ms = profile.get("planner", {}).get("total_time", 0) * 1000
    optimizer_ms = profile.get("optimizer", {}).get("total_time", 0) * 1000
    physical_planner_ms = (
            profile.get("physical_planner", {}).get("total_time", 0) * 1000
    )

    # approximation according to documentation. cannot be sure if they are really equivalent to PostgreSQL
    planning_ms = (
            planner_binding_ms
            + planner_ms
            + optimizer_ms
            + physical_planner_ms
    )

    execution_ms = (
            profile.get("query", {}).get("total_time", 0) * 1000
    )

    return {
        "planning_ms": planning_ms,
        "execution_ms": execution_ms,
        "server_total_ms": planning_ms + execution_ms,
        "plan": profile,
    }



def run_benchmark(jobs, output_dir, output_prefix, num_warm_up_runs, num_measured_runs, timeout=None, include_representation=False):
    output_dir.mkdir(exist_ok=True, parents=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    runs_file = output_dir / f"{output_prefix}_runs_{timestamp}.csv"
    summary_file = output_dir / f"{output_prefix}_summary_{timestamp}.csv"
    plans_file = output_dir / f"{output_prefix}_plans_{timestamp}.jsonl"

    random.seed(RANDOM_SEED)
    print(f"Loaded {len(jobs)} queries.")
    run_records = []
    connection = get_connection(timeout=timeout)

    try:
        print("Connection established successfully.")
        print("\nStarting warm-up executions...")
        warmup_jobs = jobs.copy()
        random.shuffle(warmup_jobs)

        for warmup_run in range(1, num_warm_up_runs + 1):
            print(f"Warm-up {warmup_run}/{num_warm_up_runs}")

            for job_index in range(len(warmup_jobs)):
                job = warmup_jobs[job_index]
                print(f"Execute query with query id {job['query_id']} as {job_index + 1}/{len(warmup_jobs)}. query")
                try:
                    execute_query(connection, job["query"])
                except duckdb.InterruptException as error:
                    label = (
                        f'{job["representation"]} {job["query_id"]}'
                        if include_representation
                        else job["query_id"]
                    )
                    print(f"Query timed out: {label}: {error}")
                except Exception as error:
                    label = (
                        f'{job["representation"]} {job["query_id"]}'
                        if include_representation
                        else job["query_id"]
                    )
                    print(f"Warm-up failed: {label}: {error}")

        print("\nStarting measured executions...")
        for measured_run in range(1, num_measured_runs + 1):
            print(f"Measured run {measured_run}/{num_measured_runs}")
            current_jobs = jobs.copy()
            random.shuffle(current_jobs)

            for job_index in range(len(current_jobs)):
                job = current_jobs[job_index]
                print(f"Execute query with query id {job['query_id']} as {job_index + 1}/{len(current_jobs)}. query")

                record = {
                    "timestamp": datetime.now().isoformat(),
                    "query_id": job["query_id"],
                    "run": measured_run,
                }
                plan_record = {
                    "query_id": job["query_id"],
                    "run": measured_run,
                }

                if include_representation:
                    record["representation"] = job["representation"]
                    plan_record["representation"] = job["representation"]

                try:
                    measurements = execute_query(connection, job["query"])
                    record.update({
                        "planning_ms": measurements["planning_ms"],
                        "execution_ms": measurements["execution_ms"],
                        "server_total_ms": measurements["server_total_ms"],
                        "error": "",
                    })
                    plan_record["plan"] = measurements["plan"]

                    with open(plans_file, "a", encoding="utf-8") as plan_file:
                        json.dump(plan_record, plan_file)
                        plan_file.write("\n")
                except duckdb.InterruptException as error:
                    record["error"] = "Query timeout"
                    print(f"Query timed out: {label}: {error}")
                except Exception as error:
                    record["error"] = str(error).replace("\n", "")
                    label = (
                        f'{job["representation"]} {job["query_id"]}'
                        if include_representation
                        else job["query_id"]
                    )
                    print(f"Query failed: {label}: {error}")

                run_records.append(record)

        print("\nBenchmark execution completed.")
    finally:
        connection.close()

    columns = ["timestamp"]
    if include_representation:
        columns.append("representation")
    columns.extend([
        "query_id",
        "run",
        "planning_ms",
        "execution_ms",
        "server_total_ms",
        "error",
    ])

    with open(runs_file, "w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(run_records)

    print(f"Individual measurements saved to: {runs_file}")

    grouped = defaultdict(list)
    for record in run_records:
        if record.get("error"):
            continue
        key = (record["representation"], record["query_id"]) if (
            include_representation
        ) else record["query_id"]
        grouped[key].append(record)

    summary_records = []
    for key, records in grouped.items():
        if include_representation:
            representation, query_id = key
            summary = {
                "representation": representation,
                "query_id": query_id,
                "successful_runs": len(records),
            }
        else:
            summary = {
                "query_id": key,
                "successful_runs": len(records),
            }

        for metric in ("planning_ms", "execution_ms", "server_total_ms"):
            values = [
                record[metric]
                for record in records
                if record.get(metric) is not None
            ]
            if not values:
                continue

            summary[f"{metric}_mean"] = statistics.mean(values)
            summary[f"{metric}_median"] = statistics.median(values)
            summary[f"{metric}_stddev"] = (
                statistics.stdev(values) if len(values) >= 2 else 0
            )
            summary[f"{metric}_min"] = min(values)
            summary[f"{metric}_max"] = max(values)

        summary_records.append(summary)

    if summary_records:
        summary_columns = list(dict.fromkeys(
            key for record in summary_records for key in record
        ))
        with open(summary_file, "w", newline="", encoding="utf-8") as output_file:
            writer = csv.DictWriter(output_file, fieldnames=summary_columns)
            writer.writeheader()
            writer.writerows(summary_records)
        print(f"Summary statistics saved to: {summary_file}")

    print(f"Execution plans saved to: {plans_file}")
