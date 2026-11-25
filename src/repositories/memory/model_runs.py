from datetime import datetime


class MemoryModelRunRepository:
    def __init__(self):
        self.runs: list[dict] = []

    def save(self, trained_at: datetime, params: dict, metrics: dict, path: str) -> int:
        run_id = len(self.runs) + 1
        self.runs.append({"id": run_id, "trained_at": trained_at, "params": params, "metrics": metrics, "path": path})
        return run_id

    def get(self, run_id: int) -> dict | None:
        return next((r for r in self.runs if r["id"] == run_id), None)

    def latest(self) -> dict | None:
        return self.runs[-1] if self.runs else None
