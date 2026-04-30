import re
from datetime import datetime
from fastapi import status, Query, HTTPException
from pydantic import BaseModel
from typing import Generic, TypeVar, Optional

T = TypeVar('T')

class BaseResponse(BaseModel):
    code: int = 0
    message: str = "success"
    data: Optional[T] = None

def success_response(data=None, message="success"):
    return {
        "code": 0,
        "message": message,
        "data": data
    }

def error_response(code: int, message: str, data=None):
    return {
        "code": code,
        "message": message,
        "data": data
    }
def parse_date_range(
    start_date: str | None = Query(None, description="起始日期，格式 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期，格式 YYYY-MM-DD"),
) -> tuple[int | None, int | None]:
    """将 YYYY-MM-DD 日期字符串解析为 Unix 时间戳（秒级）。"""
    date_pattern = re.compile(r"^\d{4}-\d{2}-\d{2}$")

    def _parse(date_str: str | None, is_end: bool = False) -> int | None:
        if date_str is None:
            return None
        if not date_pattern.match(date_str):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=error_response(
                    code=42201,
                    message=f"日期格式错误: {date_str}，应为 YYYY-MM-DD"
                )
            )
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=error_response(
                    code=42201,
                    message=f"无效日期: {date_str}"
                )
            )
        if is_end:
            dt = dt.replace(hour=23, minute=59, second=59)
        else:
            dt = dt.replace(hour=0, minute=0, second=0)
        return int(dt.timestamp())

    start_ts = _parse(start_date, is_end=False)
    end_ts = _parse(end_date, is_end=True)

    if start_ts is not None and end_ts is not None and start_ts > end_ts:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=error_response(
                code=42202,
                message="起始日期不能晚于结束日期"
            )
        )

    return start_ts, end_ts

from sqlalchemy import and_,or_
from core.models import Article
def format_search_kw(keyword: str):
    words = keyword.replace("-"," ").replace("|"," ").split(" ")
    rule = or_(*[Article.title.like(f"%{w}%") for w in words])
    return rule