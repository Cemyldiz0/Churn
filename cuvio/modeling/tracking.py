"""ExperimentTracker – MLflow sarmalayıcı. MLflow yoksa veya kapalıysa sessizce no-op."""
from __future__ import annotations

import os
from pathlib import Path


class ExperimentTracker:
    def __init__(self, enabled: bool = True, db_path: Path | str | None = None, experiment: str = "cuvio") -> None:
        self.enabled = enabled
        self._mlflow = None
        if not enabled:
            return
        try:
            os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
            import mlflow
            db = Path(db_path) if db_path else Path("artifacts") / "mlflow.db"
            db.parent.mkdir(parents=True, exist_ok=True)
            mlflow.set_tracking_uri(f"sqlite:///{db.as_posix()}")
            art = db.parent / "mlartifacts"; art.mkdir(exist_ok=True)
            if mlflow.get_experiment_by_name(experiment) is None:
                mlflow.create_experiment(experiment, artifact_location=art.resolve().as_uri())
            mlflow.set_experiment(experiment)
            self._mlflow = mlflow
        except Exception as e:                      # mlflow kurulu değil / db kilitli vb.
            self.enabled, self.error = False, str(e)

    def log_run(self, name: str, params: dict, metrics: dict) -> None:
        if not self._mlflow:
            return
        with self._mlflow.start_run(run_name=name):
            self._mlflow.log_params(params)
            self._mlflow.log_metrics({k: float(v) for k, v in metrics.items()})
