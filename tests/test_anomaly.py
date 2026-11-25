import random
from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from src.core.errors import AppError
from src.domain.models import DailyForeign, IndexDaily, Security
from src.modules.anomaly import model as m
from src.modules.anomaly.features import FEATURES, build_frame, ready
from src.modules.anomaly.service import AnomalyService
from src.repositories.memory.alerts import MemoryAlertRepository
from src.repositories.memory.daily_foreign import MemoryDailyForeignRepository
from src.repositories.memory.index import MemoryIndexRepository
from src.repositories.memory.model_runs import MemoryModelRunRepository
from src.repositories.memory.securities import MemorySecurityRepository

D0 = date(2024, 1, 1)
SYMBOLS = [f"S{i:02d}" for i in range(10)]


def trading_days(n):
    out, d = [], D0
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def synthetic(n_days=520, seed=1, spikes=()):
    """Dòng tiền ngẫu nhiên quanh 0; `spikes` = [(mã, chỉ số phiên)] được cài ròng mua cực lớn."""
    rng = random.Random(seed)
    days = trading_days(n_days)
    rows = []
    for s in SYMBOLS:
        close, left = 50_000.0, 50_000_000
        for i, d in enumerate(days):
            match = rng.uniform(80, 120) * 1e9
            net = rng.gauss(0, 5e9)
            if (s, i) in spikes:
                net = 60e9
            ret = rng.gauss(0, 0.015)
            close *= 1 + ret
            left = max(0, left - int(net / close))
            rows.append(DailyForeign(date=d, symbol=s, close_adj=close, pct_change=ret * 100, match_val=int(match),
                                     fbuy_val=int(max(net, 0) + 20e9), fsell_val=int(max(-net, 0) + 20e9),
                                     deal_val=int(rng.uniform(0, 5e9)), room_total=100_000_000, room_left=left))
    index = [IndexDaily("VN30", d, 1800 * (1 + 0.001 * i)) for i, d in enumerate(days)]
    return rows, index, days


def test_features_do_not_look_ahead():
    rows, index, days = synthetic(80)
    full = build_frame(rows, index).set_index(["symbol", "date"])
    cut = days[50]
    changed = [replace(r, fbuy_val=r.fbuy_val * 10) if r.date > cut else r for r in rows]
    other = build_frame(changed, index).set_index(["symbol", "date"])
    past = full.index.get_level_values("date") <= cut
    pd.testing.assert_frame_equal(full.loc[past, FEATURES], other.loc[past, FEATURES])


def test_z_net_matches_definition():
    rows, index, _ = synthetic(40)
    frame = build_frame(rows, index)
    s = frame[frame["symbol"] == "S00"].reset_index(drop=True)
    history = s["net_val"].iloc[10:30]
    expected = (s["net_val"].iloc[30] - history.mean()) / history.std()
    assert s["z_net"].iloc[30] == pytest.approx(expected)
    assert ready(frame)["z_net"].notna().all()


def test_forest_flags_injected_spikes():
    days = 520
    spikes = {(s, i) for s in SYMBOLS[:3] for i in (460, 480, 500)}
    rows, index, _ = synthetic(days, spikes=spikes)
    frame = ready(build_frame(rows, index))
    all_days = trading_days(days)
    cut1, cut2 = all_days[300], all_days[420]  # chia theo THỜI GIAN (bảng sắp theo mã nên không cắt theo dòng)
    train, valid = frame[frame["date"] <= cut1], frame[(frame["date"] > cut1) & (frame["date"] <= cut2)]
    test = frame[frame["date"] > cut2].reset_index(drop=True)
    trained = m.fit(train, valid, 0.02, seed=0)
    flagged = test[trained.scores(test) >= trained.threshold]
    caught = {(r.symbol, r.date) for r in flagged.itertuples()}
    injected = {(s, all_days[i]) for s, i in spikes}
    assert len(injected & caught) >= len(injected) - 1  # bắt gần hết điểm cài sẵn
    explain = m.top_features(trained, flagged.head(1))[0]
    assert len(explain) == 3 and {"name", "value", "z"} <= set(explain[0])


def test_evaluate_and_baseline_same_flag_count():
    test = pd.DataFrame({"z_net": [5, -4, 0.1, 0.2, 3, -0.3], "fwd_abn_5": [0.1, -0.08, 0.0, 0.01, None, -0.01],
                         "net_sign": [1, -1, 1, -1, 1, 1]})
    base = m.baseline_flags(test, 2)
    assert base.tolist() == [True, True, False, False, False, False]
    out = m.evaluate(test, base, event_thr=0.05)
    assert out["n"] == 5 and out["n_flags"] == 2 and out["event_hit_rate"] == 1.0 and out["lift"] == 2.5
    assert out["fwd_ret_diff"] > 0
    assert m.jaccard(np.array([1, 1, 0], bool), np.array([1, 0, 1], bool)) == pytest.approx(1 / 3)


def make_service(tmp_path, n_days=520):
    rows, index, days = synthetic(n_days, spikes={("S01", 500)})
    securities = MemorySecurityRepository([Security(s, "HOSE", "stock", in_vn30=True) for s in SYMBOLS])
    alerts = MemoryAlertRepository()
    service = AnomalyService(MemoryDailyForeignRepository(rows), MemoryIndexRepository(index), securities,
                             MemoryModelRunRepository(), alerts, tmp_path)
    return service, alerts, days


def test_train_evaluate_score_publish(tmp_path):
    service, alerts, days = make_service(tmp_path)
    run = service.train(contamination=0.02, seed=1)
    assert run.n_train > 0 and run.n_valid >= 100 and run.n_test >= 100
    ev = service.evaluation()
    assert ev.iforest.n_flags == ev.baseline.n_flags  # so ở cùng số cờ
    assert 0 <= ev.seed_stability["jaccard_mean"] <= 1 and len(ev.seed_stability["seeds"]) == 5
    scores = service.scores(days[500])
    top = scores.data[0]
    assert top.symbol == "S01" and top.is_anomaly and top.top_features[0].label
    published = service.publish_alerts()
    valid_end = date.fromisoformat(run.params["valid_end"])
    assert published > 0
    assert all(a.source == "iforest" and a.level == "high" and a.date > valid_end for a in alerts.items)
    assert service.publish_alerts() == published  # chạy lại không trùng
    assert len(alerts.items) == published


def test_model_found_by_name_when_stored_path_is_from_another_machine(tmp_path):
    service, _, _ = make_service(tmp_path)
    run = service.train(seed=1)
    stored = service._runs.get(run.run_id)
    assert "/" not in stored["path"] and "\\" not in stored["path"]  # chỉ lưu tên file
    stored["path"] = r"C:\Users\someone\models\\" + stored["path"]  # run cũ: đường dẫn Windows tuyệt đối
    assert service.scores().data  # vẫn nạp được theo tên file trong MODEL_DIR
    stored["path"] = "khong-co.joblib"
    with pytest.raises(AppError) as err:
        service.scores()
    assert err.value.code == "model_missing"


def test_train_needs_enough_history(tmp_path):
    service, _, _ = make_service(tmp_path, n_days=120)
    with pytest.raises(AppError) as err:
        service.train()
    assert err.value.code == "not_enough_data"


def test_train_refuses_without_vn30_index(tmp_path):
    """18/11/2026 trên VPS: backfill dừng giữa bước chỉ số, train vẫn chạy với lợi suất thường thay lợi suất vượt VN30."""
    service, _, _ = make_service(tmp_path)
    service._index = MemoryIndexRepository([])   # thiếu hẳn VN30 (thiếu một phần thì dòng thiếu bị ready() loại)
    with pytest.raises(AppError) as err:
        service.train()
    assert err.value.code == "missing_index" and "backfill" in err.value.message


def test_scores_without_model(tmp_path):
    service, _, _ = make_service(tmp_path, n_days=60)
    with pytest.raises(AppError) as err:
        service.scores()
    assert err.value.code == "no_model"
