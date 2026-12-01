from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config.settings import Settings, get_settings
from app.core.auth import get_current_user, require_active_user_session, get_db
from app.models.schemas import InsightsResponse, InsightRow

router = APIRouter(prefix="/api", tags=["insights"])


@router.get("/dashboard", response_model=InsightsResponse)
def dashboard_insights(
    current_user=Depends(get_current_user),
    active_session=Depends(require_active_user_session),
    settings: Settings = Depends(get_settings),
) -> InsightsResponse:
    data_path = settings.resolved_dashboard_data_path
    if not data_path.exists():
        raise HTTPException(status_code=500, detail=f"Dashboard data file not found: {data_path}")

    try:
        df = pd.read_excel(data_path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to read dashboard data file: {exc}")

    rows: list[InsightRow] = []
    for _, record in df.iterrows():
        rows.append(
            InsightRow(
                month=str(record.get("Month", "")),
                total_users=int(record.get("Total Users", 0) or 0),
                active_users=int(record.get("Active Users", 0) or 0),
                query_hits=int(record.get("Query Hits", 0) or 0),
                correct_output=int(record.get("Correct Output", 0) or 0),
                feedback_captured=int(record.get("Feedback Captured", 0) or 0),
                incidents_raised=int(record.get("Incidents Raised", 0) or 0),
            )
        )

    return InsightsResponse(rows=rows)
