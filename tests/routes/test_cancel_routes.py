def test_cancel_page_renders(client):
    resp = client.get("/cancel")
    assert resp.status_code == 200
    assert "Отмена записи" in resp.get_data(as_text=True)


def test_search_ok(client, mock_api_server, booked_appointment):
    resp = client.post("/api/cancel/search", json={"patient_id": "1001"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert len(body["appointments"]) == 1


def test_search_validation_error(client, mock_api_server):
    resp = client.post("/api/cancel/search", json={"patient_id": "abc"})
    assert resp.status_code == 400
    assert resp.get_json()["code"] == "validation_error"


def test_search_not_found(client, mock_api_server):
    resp = client.post("/api/cancel/search", json={"patient_id": "999999"})
    assert resp.status_code == 404
    assert resp.get_json()["code"] == "not_found"


def test_search_simulate_error(client, mock_api_server):
    resp = client.post("/api/cancel/search", json={
        "patient_id": "1001",
        "simulate_error": True,
    })
    assert resp.status_code == 502
    assert resp.get_json()["code"] == "api_error"


def test_confirm_ok(client, mock_api_server, booked_appointment):
    resp = client.post("/api/cancel/confirm", json={
        "appointment_id": booked_appointment["id"],
        "patient_id": 1001,
    })
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["appointment"]["status"] == "cancelled"


def test_confirm_twice_returns_409(client, mock_api_server, booked_appointment):
    payload = {
        "appointment_id": booked_appointment["id"],
        "patient_id": 1001,
    }
    client.post("/api/cancel/confirm", json=payload)
    resp = client.post("/api/cancel/confirm", json=payload)
    assert resp.status_code == 409
    assert resp.get_json()["code"] == "already_cancelled"


def test_confirm_unknown_returns_404(client, mock_api_server):
    resp = client.post("/api/cancel/confirm", json={
        "appointment_id": "00000000-0000-0000-0000-000000000000",
        "patient_id": 1001,
    })
    assert resp.status_code == 404
    assert resp.get_json()["code"] == "not_found"