"""Phân ngành: ICB supersector (cấp 2) suy ra từ icbCode 4 chữ số của SSI, ghi đè được bằng config/sectors_vn30.csv.

SSI trả icbCode/icbName ở cấp 4 (ví dụ 8355 "Ngân hàng", 9537 "Phần mềm", 3577 "Thực phẩm"). Cấp 4 quá mịn cho
heatmap 30 mã nên dự án gộp lên supersector theo 2 chữ số đầu của mã ICB (chuẩn ICB 2012: 8355 → 83xx Banks).
"""
import csv
from pathlib import Path

from src.core.config import ROOT

SECTORS_CSV = ROOT / "config" / "sectors_vn30.csv"
CSV_FIELDS = ["symbol", "icb_code", "icb_name", "sector", "source"]

# ICB 2012 supersector (2 chữ số đầu của mã 4 chữ số) → tên tiếng Việt dùng trên dashboard
SUPERSECTORS = {
    "05": "Dầu khí",
    "13": "Hoá chất",
    "17": "Tài nguyên cơ bản",
    "23": "Xây dựng & vật liệu",
    "27": "Hàng & dịch vụ công nghiệp",
    "33": "Ô tô & phụ tùng",
    "35": "Thực phẩm & đồ uống",
    "37": "Hàng cá nhân & gia dụng",
    "45": "Y tế",
    "53": "Bán lẻ",
    "55": "Truyền thông",
    "57": "Du lịch & giải trí",
    "65": "Viễn thông",
    "75": "Tiện ích",
    "83": "Ngân hàng",
    "85": "Bảo hiểm",
    "86": "Bất động sản",
    "87": "Dịch vụ tài chính",
    "95": "Công nghệ",
}


def sector_from_icb(icb_code: str | None) -> str | None:
    code = (icb_code or "").strip()
    return SUPERSECTORS.get(code[:2]) if len(code) == 4 and code.isdigit() else None


def load_sector_overrides(path: Path = SECTORS_CSV) -> dict[str, str]:
    """symbol → sector từ CSV. Không có file thì trả {} (dùng sector_from_icb)."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {row["symbol"].strip().upper(): row["sector"].strip()
                for row in csv.DictReader(f) if row.get("symbol") and row.get("sector")}


def write_sector_csv(rows: list[dict], path: Path = SECTORS_CSV) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["sector"] or "", r["symbol"])))
