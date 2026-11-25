from datetime import date

from fastapi import APIRouter, Depends
from fastapi.responses import Response

from src import container
from src.modules.report.service import ReportService

router = APIRouter(prefix="/report", tags=["report"])


@router.get("/daily.pdf", response_class=Response,
            responses={200: {"content": {"application/pdf": {}}, "description": "Báo cáo PDF"},
                       404: {"description": "Không có số liệu khối ngoại cho ngày này"}})
def daily_pdf(date: date | None = None, service: ReportService = Depends(container.report_service)) -> Response:
    """Báo cáo cuối ngày (PDF): tổng mua/bán/ròng VN30, top 5 mua/bán ròng, cảnh báo, bất thường học máy, chất lượng
    dữ liệu. Bỏ trống `date` = phiên mới nhất. Ngày không có số liệu (cuối tuần, lễ) → 404."""
    day, content = service.pdf(date)
    return Response(content, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="ffr_{day.isoformat()}.pdf"'})
