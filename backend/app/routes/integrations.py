from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Repair
from app.integrations.normalize import normalize_repair
from app.models.repair import RepairResponse


router = APIRouter(prefix="/integrations", tags=["integrations"])


def find_existing(db: Session, dealership_id: str, repair_order_id: str):
    return db.scalar(
        select(Repair).where(
            Repair.dealership_id == dealership_id,
            Repair.repair_order_id == repair_order_id,
        )
    )


def same_payload(existing: Repair, payload) -> bool:
    fields = (
        "dealership_id",
        "repair_order_id",
        "vehicle_vin",
        "symptom",
        "diagnosis",
        "fix",
        "outcome",
    )

    return all(
        getattr(existing, field) == getattr(payload, field)
        for field in fields
    )


def handle_existing(existing, payload, response: Response):
    if same_payload(existing, payload):
        response.status_code = 200
        return existing

    raise HTTPException(
        status_code=409,
        detail="Conflicting data for an existing repair order",
    )


@router.post(
    "/{source}/repairs",
    response_model=RepairResponse,
    status_code=201,
)
def ingest_external_repair(
    source: str,
    response: Response,
    payload: dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
):
    repair_data = normalize_repair(source, payload)

    existing = find_existing(
        db,
        repair_data.dealership_id,
        repair_data.repair_order_id,
    )

    if existing:
        return handle_existing(existing, repair_data, response)

    repair = Repair(**repair_data.model_dump())
    db.add(repair)

    try:
        db.commit()
        db.refresh(repair)
        return repair

    except IntegrityError:
        db.rollback()

        # Another request may have inserted this repair.
        existing = find_existing(
            db,
            repair_data.dealership_id,
            repair_data.repair_order_id,
        )

        if existing:
            return handle_existing(existing, repair_data, response)

        raise HTTPException(
            409,
            "Repair could not be inserted due to a constraint conflict",
        )
