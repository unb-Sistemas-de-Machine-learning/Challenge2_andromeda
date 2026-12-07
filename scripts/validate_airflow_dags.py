import os
import sys
from pathlib import Path

from airflow.models import DagBag


EXPECTED_DAGS = {"00_smoke_test", "raw_to_silver", "silver_to_gold"}
AUTOMATIC_DAGS = {"raw_to_silver", "silver_to_gold"}


def main() -> int:
    dag_folder = Path(
        os.getenv("AIRFLOW__CORE__DAGS_FOLDER", "/opt/airflow/dags")
    )
    dag_bag = DagBag(dag_folder=str(dag_folder), include_examples=False)
    failures: list[str] = []
    dag_ids = set(dag_bag.dag_ids)

    if dag_bag.import_errors:
        failures.extend(
            f"{path}: {error}" for path, error in dag_bag.import_errors.items()
        )

    missing = EXPECTED_DAGS - dag_ids
    if missing:
        failures.append(f"Expected DAGs were not loaded: {sorted(missing)}")

    for dag_id in AUTOMATIC_DAGS & dag_ids:
        dag = dag_bag.dags.get(dag_id)
        if dag is not None and dag.is_paused_upon_creation:
            failures.append(f"{dag_id} is configured to start paused.")

    if failures:
        print("Airflow DAG validation failed:")
        print("\n".join(f"- {failure}" for failure in failures))
        return 1

    print(f"Loaded and validated DAGs: {', '.join(sorted(dag_ids))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
