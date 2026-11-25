from datetime import date

from fastapi import APIRouter, Depends

from src import container
from src.core.schemas import ListOut
from src.modules.anomaly.schemas import AnomalyScoreOut, EvaluationOut, TrainIn, TrainOut
from src.modules.anomaly.service import AnomalyService

router = APIRouter(prefix="/anomaly", tags=["anomaly"])


@router.post("/train", response_model=TrainOut)
def train(body: TrainIn = TrainIn(), service: AnomalyService = Depends(container.anomaly_service)):
    """Huấn luyện (≈ 10–20 giây, gồm 5 seed để đo độ ổn định) rồi ghi cờ ngoài mẫu vào bảng cảnh báo."""
    result = service.train(body.train_end, body.valid_end, body.contamination, body.seed)
    service.publish_alerts(run_id=result.run_id)
    return result


@router.get("/scores", response_model=ListOut[AnomalyScoreOut])
def scores(date: date | None = None, run_id: int | None = None, only_anomalies: bool = False,
           service: AnomalyService = Depends(container.anomaly_service)):
    return service.scores(date, run_id, only_anomalies)


@router.get("/evaluation", response_model=EvaluationOut)
def evaluation(run_id: int | None = None, service: AnomalyService = Depends(container.anomaly_service)):
    return service.evaluation(run_id)
