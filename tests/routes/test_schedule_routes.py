def test_schedule_ok(client, mock_api_server):
    resp = client.get("/api/schedule")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert len(body["doctors"]) == 3
    assert "specialties" in body


def test_schedule_filter_specialty(client, mock_api_server):
    resp = client.get("/api/schedule?specialty=therapy")
    body = resp.get_json()
    for d in body["doctors"]:
        assert d["specialty_id"] == "therapy"


def test_schedule_simulate_error(client, mock_api_server):
    resp = client.get("/api/schedule?simulate_error=1")
    assert resp.status_code == 502
    assert resp.get_json()["status"] == "error"


def test_doctor_detail_ok(client, mock_api_server):
    resp = client.get("/api/schedule/1")
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["doctor"]["id"] == "1"


def test_doctor_detail_404(client, mock_api_server):
    resp = client.get("/api/schedule/nonexistent")
    assert resp.status_code == 404


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"