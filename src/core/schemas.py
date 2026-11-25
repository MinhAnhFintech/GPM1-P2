"""Vỏ response dùng chung: mọi API trả danh sách đều có dạng {"as_of": ..., "data": [...]}.

as_of là thời điểm dữ liệu mới nhất: ngày (dữ liệu theo phiên) hoặc thời điểm (dữ liệu realtime / danh mục).
"""
from datetime import date, datetime
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ListOut(BaseModel, Generic[T]):
    as_of: datetime | date | None
    data: list[T]
