import pytest

from app.services.schedule_service import (
    ScheduleServiceError,
    get_doctor_schedule,
    get_schedule_catalog,
)


def test_catalog_has_doctors_and_specialties(mock_api_server):
    catalog = get_schedule_catalog()
    assert len(catalog["doctors"]) == 3
    assert catalog["specialties"][0]["id"] == "all"


def test_catalog_has_slot_details(mock_api_server):
    catalog = get_schedule_catalog()
    for doc in catalog["doctors"]:
        assert "slot_details_by_date" in doc
        for slots in doc["slot_details_by_date"].values():
            for s in slots:
                assert isinstance(s["slot_id"], int) and s["slot_id"] > 0
                assert isinstance(s["time"], str) and ":" in s["time"]


def test_total_free_slots_is_27(mock_api_server):
    catalog = get_schedule_catalog()
    total = sum(
        len(times) for doc in catalog["doctors"]
        for times in doc["slots_by_date"].values()
    )
    assert total == 27


def test_no_free_slots_when_all_booked(mock_api_server):
    from api_client import APIClient
    api = APIClient()
    for slot in api.get_schedule():
        api.create_appointment(1001, slot["id"])

    catalog = get_schedule_catalog()
    total = sum(
        len(times) for doc in catalog["doctors"]
        for times in doc["slots_by_date"].values()
    )
    assert total == 0


def test_get_doctor_schedule_not_found(mock_api_server):
    assert get_doctor_schedule("nonexistent") is None


def test_simulate_error(mock_api_server):
    with pytest.raises(ScheduleServiceError):
        get_schedule_catalog(simulate_error=True)