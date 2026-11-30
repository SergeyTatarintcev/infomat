import pytest

from app.services.appointment_service import (
    AppointmentBookingError,
    book_patient_appointment,
    validate_booking_input,
)
from app.services.schedule_service import get_schedule_catalog


def _make_payload(patient_id=1001, doctor_index=0):
    catalog = get_schedule_catalog()
    doc = catalog["doctors"][doctor_index]
    date_iso = next(d for d, s in doc["slots_by_date"].items() if s)
    slot = doc["slot_details_by_date"][date_iso][0]
    return validate_booking_input(
        raw_patient_id=patient_id,
        raw_slot_id=slot["slot_id"],
        doctor_id=doc["id"],
        date_iso=date_iso,
        time_str=slot["time"],
    )


def test_booking_creates_active(mock_api_server):
    payload = _make_payload()
    apt = book_patient_appointment(payload)
    assert apt["status"] == "active"
    assert apt["patient_id"] == 1001
    assert apt["slot_id"] == payload.slot_id
    assert apt["source"] == "api"


def test_booking_idempotent_for_same_patient(mock_api_server):
    payload = _make_payload()
    first = book_patient_appointment(payload)
    second = book_patient_appointment(payload)
    assert first["id"] == second["id"]


def test_double_booking_different_patient_returns_conflict(mock_api_server):
    p1 = _make_payload(patient_id=1001)
    book_patient_appointment(p1)

    p2 = validate_booking_input(
        raw_patient_id=1002,
        raw_slot_id=p1.slot_id,
        doctor_id=p1.doctor_id,
        date_iso=p1.date_iso,
        time_str=p1.time_str,
    )
    with pytest.raises(AppointmentBookingError) as exc:
        book_patient_appointment(p2)
    assert exc.value.status_code in (400, 409)
    assert exc.value.slot_conflict is True


def test_slot_mismatch_rejected_before_api(mock_api_server):
    catalog = get_schedule_catalog()
    doc = catalog["doctors"][0]
    date_iso = next(d for d, s in doc["slots_by_date"].items() if s)
    real_slot = doc["slot_details_by_date"][date_iso][0]

    payload = validate_booking_input(
        raw_patient_id=1001,
        raw_slot_id=real_slot["slot_id"],
        doctor_id=doc["id"],
        date_iso=date_iso,
        time_str="23:59",  # не совпадает
    )
    with pytest.raises(AppointmentBookingError) as exc:
        book_patient_appointment(payload)
    assert exc.value.slot_conflict is True
    assert exc.value.status_code == 400