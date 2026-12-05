from typing import Any

from fastapi import HTTPException
from pydantic import ValidationError

from app.models.repair import RepairCreate


SOURCE_MAPPINGS = {
    "alpha": {
        "dealership_id": "dealer_id",
        "repair_order_id": "ro_number",
        "vehicle_vin": "vin",
        "symptom": "complaint",
        "diagnosis": "cause",
        "fix": "correction",
        "outcome": "result",
    },
    "beta": {
        "dealership_id": "store_id",
        "repair_order_id": "ticket_no",
        "vehicle_vin": "vehicle_vin",
        "symptom": "customer_complaint",
        "diagnosis": "diagnosis",
        "fix": "work_performed",
        "outcome": "repair_result",
    },
    "gamma": {
        "dealership_id": "rooftop",
        "repair_order_id": "order",
        "vehicle_vin": "vin",
        "symptom": "concern",
        "diagnosis": "finding",
        "fix": "action",
        "outcome": "outcome",
    },
}


def normalize_repair(source: str, payload: dict[str, Any]) -> RepairCreate:
    mapping = SOURCE_MAPPINGS.get(source)

    if mapping is None:
        raise HTTPException(404, "Unknown integration source")

    normalized = {
        canonical: payload.get(external)
        for canonical, external in mapping.items()
        if external in payload
    }

    try:
        return RepairCreate.model_validate(normalized)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=exc.errors(
                include_input=False,
                include_context=False,
            ),
        )
