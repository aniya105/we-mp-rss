import pytest
from fastapi import HTTPException
from apis.base import parse_date_range


class TestParseDateRange:
    def test_start_date_only(self):
        start_ts, end_ts = parse_date_range("2025-01-15", None)
        assert start_ts is not None
        assert end_ts is None
        assert start_ts > 0

    def test_end_date_only(self):
        start_ts, end_ts = parse_date_range(None, "2025-01-15")
        assert start_ts is None
        assert end_ts is not None
        assert end_ts > 0

    def test_valid_range(self):
        start_ts, end_ts = parse_date_range("2025-01-15", "2025-01-20")
        assert start_ts is not None
        assert end_ts is not None
        assert start_ts < end_ts
        assert end_ts - start_ts == 5 * 86400 + 86399

    def test_same_day_range(self):
        start_ts, end_ts = parse_date_range("2025-01-15", "2025-01-15")
        assert start_ts < end_ts
        assert end_ts - start_ts == 86399

    def test_invalid_format_raises_422(self):
        with pytest.raises(HTTPException) as exc_info:
            parse_date_range("2025/01/15", None)
        assert exc_info.value.status_code == 422

    def test_invalid_date_raises_422(self):
        with pytest.raises(HTTPException) as exc_info:
            parse_date_range("2025-13-01", None)
        assert exc_info.value.status_code == 422

    def test_start_after_end_raises_422(self):
        with pytest.raises(HTTPException) as exc_info:
            parse_date_range("2025-01-20", "2025-01-15")
        assert exc_info.value.status_code == 422

    def test_both_none_returns_none_tuple(self):
        start_ts, end_ts = parse_date_range(None, None)
        assert start_ts is None
        assert end_ts is None

    def test_valid_leap_year(self):
        start_ts, end_ts = parse_date_range("2024-02-29", "2024-02-29")
        assert start_ts is not None
        assert end_ts is not None
        assert end_ts - start_ts == 86399

    def test_invalid_leap_year_raises_422(self):
        with pytest.raises(HTTPException) as exc_info:
            parse_date_range("2023-02-29", None)
        assert exc_info.value.status_code == 422

    def test_whitespace_date_raises_422(self):
        with pytest.raises(HTTPException) as exc_info:
            parse_date_range(" 2025-01-15", None)
        assert exc_info.value.status_code == 422
