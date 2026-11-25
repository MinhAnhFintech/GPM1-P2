from datetime import datetime

from sqlalchemy import Engine, insert, select

from src.repositories.sql.tables import model_runs


class SqlModelRunRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def save(self, trained_at: datetime, params: dict, metrics: dict, path: str) -> int:
        with self._engine.begin() as conn:
            return conn.execute(insert(model_runs).values(trained_at=trained_at, params_json=params,
                                                          metrics_json=metrics, path=path)
                                .returning(model_runs.c.id)).scalar_one()

    def get(self, run_id: int) -> dict | None:
        return self._one(select(model_runs).where(model_runs.c.id == run_id))

    def latest(self) -> dict | None:
        return self._one(select(model_runs).order_by(model_runs.c.id.desc()).limit(1))

    def _one(self, query) -> dict | None:
        with self._engine.connect() as conn:
            row = conn.execute(query).first()
        if row is None:
            return None
        m = row._mapping
        return {"id": m["id"], "trained_at": m["trained_at"], "params": m["params_json"],
                "metrics": m["metrics_json"], "path": m["path"]}
