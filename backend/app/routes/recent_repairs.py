from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Repair

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/repairs")
def recent_repairs(
    dealership_id: str | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Repair)

    if dealership_id:
        query = query.where(Repair.dealership_id == dealership_id)

    records = db.scalars(
        query.order_by(
            Repair.created_at.desc(),
            Repair.id.desc(),
        ).limit(limit)
    ).all()

    return [
        {
            "id": r.id,
            "dealership_id": r.dealership_id,
            "repair_order_id": r.repair_order_id,
            "symptom": r.symptom,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in records
    ]
