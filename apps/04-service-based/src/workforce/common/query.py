"""一覧の許可入力とJSTの日付境界を、SQL値から独立して検証する."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

JST = ZoneInfo("Asia/Tokyo")


class Query(BaseModel):
    """不明なfieldと過大pageを拒否し、default20/最大50件を固定する."""

    model_config = ConfigDict(extra="forbid")
    q: str = Field(default="", max_length=100)
    department: str = Field(default="", max_length=80)
    status: str = Field(default="", max_length=10)
    sort: str = Field(default="id_asc", max_length=20)
    hidden: bool = False
    page: int = Field(default=1, ge=1, le=100)
    size: int = Field(default=20, ge=1, le=50)
    employee_id: int = Field(default=0, ge=0)
    day: str = Field(default="", max_length=10)
    notice: Literal["", "saved"] = ""

    def day_bounds(self) -> tuple[datetime | None, datetime | None]:
        """JSTの指定日を、開始包含/翌日開始除外のUTC区間へ変換する."""
        if not self.day:
            return None, None
        start = datetime.combine(date.fromisoformat(self.day), time.min, tzinfo=JST)
        return start.astimezone(UTC), (start + timedelta(days=1)).astimezone(UTC)
