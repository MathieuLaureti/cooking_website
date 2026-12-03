from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict


class MatchCheckerReviewItem(BaseModel):
    id: int
    match_checker_id: int
    title: str
    snippet: Dict[str, Any]
    suggested_action: str
    source_layer: str
    confidence: Optional[float] = None
    model_config = ConfigDict(from_attributes=True)


class MatchCheckerQaRunCreate(BaseModel):
    use_laya: bool = False
    force_rescan: bool = False


class MatchCheckerQaRunItem(BaseModel):
    id: int
    status: str
    use_laya: bool
    force_rescan: bool = False
    total_rows: Optional[int] = None
    queued_count: int
    pipeline_layer: Optional[str] = None
    layer_current: Optional[int] = None
    layer_total: Optional[int] = None
    error: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    progress_label: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)