def _first_slot(client):
    doctors = client.get("/api/schedule").get_json()["doctors"]
    doc = doctors[0]
    details = client.get(f"/api/schedule/{doc['id']}").get_json()["doctor"]
    date_iso = next(d for d, s in details["slots_by_date"].items() if s)
    slot = details["slot_details_by_date"][date_iso][0]
    return doc, date_iso, slot


def test_book_page_without_params(client):
    resp = client.get("/book")
    assert resp.status_code == 200
    assert "Не переданы параметры" in resp.get_data(as_text=True)


def test_book_page_unknown_doctor(client, mock_api_server):
    resp = client.get("/book?doctor_id=nonexistent&date=2026-01-01&time=09:00")
    assert resp.status_code == 200
    assert "не найден" in resp.get_data(as_text=True).lower()


def test_create_appointment_ok(client, mock_api_server):
    doc, date_iso, slot = _first_slot(client)
    resp = client.post("/api/appointments", json={
        "patient_id": "1001",
        "slot_id": slot["slot_id"],
        "doctor_id": doc["id"],
        "date": date_iso,
        "time": slot["time"],
    })
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["appointment"]["status"] == "active"


def test_create_appointment_invalid_patient(client, mock_api_server):
    doc, date_iso, slot = _first_slot(client)
    resp = client.post("/api/appointments", json={
        "patient_id": "abc",
        "slot_id": slot["slot_id"],
        "doctor_id": doc["id"],
        "date": date_iso,
        "time": slot["time"],
    })
    assert resp.status_code == 400


def test_create_appointment_no_json(client):
    resp = client.post(
        "/api/appointments",
        data="garbage",
        content_type="text/plain",
    )
    assert resp.status_code == 400


def test_check_appointment_found(client, mock_api_server):
    doc, date_iso, slot = _first_slot(client)
    payload = {
        "patient_id": "1001",
        "slot_id": slot["slot_id"],
        "doctor_id": doc["id"],
        "date": date_iso,
        "time": slot["time"],
    }
    client.post("/api/appointments", json=payload)

    resp = client.post("/api/appointments/check", json=payload)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["found"] is True
    assert body["appointment"]["patient_id"] == 1001


def test_check_appointment_not_found(client, mock_api_server):
    doc, date_iso, slot = _first_slot(client)
    payload = {
        "patient_id": "1001",
        "slot_id": slot["slot_id"],
        "doctor_id": doc["id"],
        "date": date_iso,
        "time": slot["time"],
    }
    resp = client.post("/api/appointments/check", json=payload)
    body = resp.get_json()
    assert body["found"] is False