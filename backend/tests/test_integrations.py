from app.integrations.normalize import normalize_repair


VIN = "1HGCM82633A004352"


def alpha_payload(dealer="DEALER-001", order="RO-1001"):
    return {
        "dealer_id": dealer,
        "ro_number": order,
        "vin": VIN,
        "complaint": "Engine rattles during startup",
        "cause": "Worn timing chain tensioner",
        "correction": "Replaced tensioner",
        "result": "Noise resolved",
    }


def beta_payload(dealer="DEALER-001", order="RO-1001"):
    return {
        "store_id": dealer,
        "ticket_no": order,
        "vehicle_vin": VIN,
        "customer_complaint": "Engine rattles during startup",
        "diagnosis": "Worn timing chain tensioner",
        "work_performed": "Replaced tensioner",
        "repair_result": "Noise resolved",
    }


def gamma_payload(dealer="DEALER-001", order="RO-1001"):
    return {
        "rooftop": dealer,
        "order": order,
        "vin": VIN,
        "concern": "Engine rattles during startup",
        "finding": "Worn timing chain tensioner",
        "action": "Replaced tensioner",
        "outcome": "Noise resolved",
    }


def test_all_sources_normalize_identically():
    outputs = [
        normalize_repair(source, payload).model_dump()
        for source, payload in [
            ("alpha", alpha_payload()),
            ("beta", beta_payload()),
            ("gamma", gamma_payload()),
        ]
    ]

    assert outputs[0] == outputs[1] == outputs[2]


def test_ingest_all_sources(client):
    for index, (source, factory) in enumerate([
        ("alpha", alpha_payload),
        ("beta", beta_payload),
        ("gamma", gamma_payload),
    ]):
        response = client.post(
            f"/integrations/{source}/repairs",
            json=factory(order=f"RO-{index}"),
        )

        assert response.status_code == 201
        assert response.json()["dealership_id"] == "DEALER-001"


def test_identical_retry_returns_existing(client):
    payload = alpha_payload()

    first = client.post("/integrations/alpha/repairs", json=payload)
    second = client.post("/integrations/alpha/repairs", json=payload)

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]


def test_cross_source_duplicate(client):
    first = client.post(
        "/integrations/alpha/repairs",
        json=alpha_payload(),
    )

    second = client.post(
        "/integrations/beta/repairs",
        json=beta_payload(),
    )

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]


def test_conflicting_duplicate_rejected(client):
    first = alpha_payload()
    second = alpha_payload()
    second["complaint"] = "Transmission slipping"

    assert client.post(
        "/integrations/alpha/repairs",
        json=first,
    ).status_code == 201

    assert client.post(
        "/integrations/alpha/repairs",
        json=second,
    ).status_code == 409


def test_missing_required_field(client):
    payload = beta_payload()
    del payload["vehicle_vin"]

    response = client.post(
        "/integrations/beta/repairs",
        json=payload,
    )

    assert response.status_code == 422


def test_same_order_different_dealership(client):
    first = gamma_payload(dealer="DEALER-001")
    second = gamma_payload(dealer="DEALER-002")

    assert client.post(
        "/integrations/gamma/repairs",
        json=first,
    ).status_code == 201

    assert client.post(
        "/integrations/gamma/repairs",
        json=second,
    ).status_code == 201
