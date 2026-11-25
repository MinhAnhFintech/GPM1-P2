from datetime import datetime

from fastapi.testclient import TestClient

from src import container
from src.api.main import app
from src.core.config import VN_TZ
from src.domain.models import Security
from src.modules.securities.service import SecuritiesService
from src.repositories.memory.securities import MemorySecurityRepository

NOW = datetime(2026, 11, 9, 10, 0, tzinfo=VN_TZ)


def client():
    repo = MemorySecurityRepository([
        Security("ACB", "HOSE", "stock", sector="Ngân hàng", in_vn30=True),
        Security("VCB", "HOSE", "stock", sector="Ngân hàng", in_vn30=True),
        Security("FPT", "HOSE", "stock", sector="Công nghệ", in_vn30=True),
        Security("GDT", "HOSE", "stock", sector=None),
    ])
    app.dependency_overrides[container.securities_service] = lambda: SecuritiesService(repo, clock=lambda: NOW)
    return TestClient(app)


def teardown_function():
    app.dependency_overrides.clear()


def test_list_vn30_has_envelope():
    body = client().get("/securities", params={"basket": "VN30"}).json()
    assert body["as_of"] == "2026-11-09T10:00:00+07:00"
    assert [s["symbol"] for s in body["data"]] == ["ACB", "FPT", "VCB"]


def test_filter_by_sector_and_all_board():
    c = client()
    assert [s["symbol"] for s in c.get("/securities", params={"sector": "Công nghệ"}).json()["data"]] == ["FPT"]
    assert len(c.get("/securities").json()["data"]) == 4


def test_sectors_sorted_by_size():
    data = client().get("/sectors").json()["data"]
    assert data == [{"sector": "Ngân hàng", "symbols": ["ACB", "VCB"]}, {"sector": "Công nghệ", "symbols": ["FPT"]}]


def test_unknown_basket_is_400():
    response = client().get("/securities", params={"basket": "VN100"})
    assert response.status_code == 400 and response.json()["error"]["code"] == "unknown_basket"


def test_ingest_validation_error_format():
    response = TestClient(app).post("/ingest/daily", json={"start": "2026-11-06", "end": "2026-11-01"})
    assert response.status_code == 422 and response.json()["error"]["code"] == "invalid_input"
