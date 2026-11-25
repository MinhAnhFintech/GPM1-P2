"""Lập config/sectors_vn30.csv từ thành phần VN30 hiện tại của SSI (ngành = ICB supersector từ icbCode).

python -m scripts.build_sectors

File CSV được commit và có thể sửa tay: cột `sector` ghi đè ngành tự suy ra khi ingest.
"""
from src.core.config import get_settings, now_vn
from src.modules.ingest.sectors import SECTORS_CSV, sector_from_icb, write_sector_csv
from src.ssi.client import SSIClient


def main() -> None:
    source = f"SSI securitiesByBoard?index=VN30 ngày {now_vn():%Y-%m-%d}; sector = ICB supersector (2 số đầu icbCode)"
    with SSIClient(get_settings()) as client:
        members = client.securities(index="VN30")
    rows = [{"symbol": r["symbol"].upper(), "icb_code": r.get("icbCode"), "icb_name": r.get("icbName"),
             "sector": sector_from_icb(r.get("icbCode")) or "", "source": source} for r in members]
    write_sector_csv(rows)
    unmapped = [r["symbol"] for r in rows if not r["sector"]]
    print(f"Ghi {len(rows)} mã vào {SECTORS_CSV}" + (f"; CHƯA có ngành: {unmapped}" if unmapped else ""))


if __name__ == "__main__":
    main()
