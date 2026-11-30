import pytest

from app.services.cancel_service import (
    AppointmentAlreadyCancelledError,
    AppointmentNotFoundError,
    ValidationError,
    cancel_patient_appointment,
    find_patient_appointments,
)


def test_find_returns_appointment(booked_appointment):
    items = find_patient_appointments(patient_id=1001)
    assert len(items) == 1
    item = items[0]
    assert item["id"] == booked_appointment["id"]
    assert item["booking_code"] == booked_appointment["id"]
    assert item["status"] == "active"
    assert item["doctor_name"]


def test_find_by_booking_code(booked_appointment):
    items = find_patient_appointments(
        patient_id=1001,
        booking_code=booked_appointment["id"],
    )
    assert len(items) == 1


def test_find_unknown_patient(mock_api_server):
    with pytest.raises(AppointmentNotFoundError):
        find_patient_appointments(patient_id=999999)


def test_find_without_patient_id_raises(mock_api_server):
    with pytest.raises(ValidationError):
        find_patient_appointments(booking_code="x")


def test_cancel_succeeds_and_frees_slot(booked_appointment):
    from api_client import APIClient

    result = cancel_patient_appointment(
        booked_appointment["id"], patient_id=1001,
    )
    assert result["status"] == "cancelled"

    api = APIClient()
    schedule = api.get_schedule()
    assert any(s["id"] == booked_appointment["slot_id"] for s in schedule)


def test_cancel_twice_raises(booked_appointment):
    cancel_patient_appointment(booked_appointment["id"], patient_id=1001)
    with pytest.raises(AppointmentAlreadyCancelledError):
        cancel_patient_appointment(booked_appointment["id"], patient_id=1001)


def test_cancel_unknown_raises_not_found(mock_api_server):
    with pytest.raises(AppointmentNotFoundError):
        cancel_patient_appointment(
            "999999",
            patient_id=1001,
        )


@pytest.mark.parametrize("bad_id", ["not-a-uuid", "12345", "apt-1001"])
def test_cancel_invalid_id_raises_validation(booked_appointment, bad_id):
    with pytest.raises(ValidationError):
        cancel_patient_appointment(bad_id, patient_id=1001)


def test_cancel_without_patient_id_raises(booked_appointment):
    with pytest.raises(ValidationError):
        cancel_patient_appointment(booked_appointment["id"], patient_id=None)