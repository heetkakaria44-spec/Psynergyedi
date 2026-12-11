"""Wellness dashboard aggregation API endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.interaction.dashboard_service import get_dashboard_data
from app.interaction.schemas import DashboardResponse

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
)


@router.get("", response_model=DashboardResponse)
def read_dashboard(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> DashboardResponse:
    """Aggregate authenticated user wellness overview data."""
    return get_dashboard_data(db=db, current_user=current_user)
