import pytest

from config import Config
from app.services.appointment_service import (
    AppointmentBookingError,
    validate_booking_input,
)


@pytest.fixture(autouse=True)
def api_mode(monkeypatch):
    monkeypatch.setattr(Config, "SCHEDULE_SOURCE", "api")


def test_valid_input_returns_payload():
    payload = validate_booking_input(
        raw_patient_id="1001",
        raw_slot_id="42",
        doctor_id="doc-101",
        date_iso="2026-01-01",
        time_str="09:00",
    )
    assert payload.patient_id == 1001
    assert payload.slot_id == 42
    assert payload.doctor_id == "doc-101"
    assert payload.date_iso == "2026-01-01"
    assert payload.time_str == "09:00"


@pytest.mark.parametrize("kwargs,fragment", [
    (dict(raw_patient_id="", raw_slot_id=1, doctor_id="doc-1",
          date_iso="2026-01-01", time_str="09:00"), "Введите идентификатор"),
    (dict(raw_patient_id="abc", raw_slot_id=1, doctor_id="doc-1",
          date_iso="2026-01-01", time_str="09:00"), "только цифры"),
    (dict(raw_patient_id=0, raw_slot_id=1, doctor_id="doc-1",
          date_iso="2026-01-01", time_str="09:00"), "положительным"),
    (dict(raw_patient_id="9" * 13, raw_slot_id=1, doctor_id="doc-1",
          date_iso="2026-01-01", time_str="09:00"), "слишком длинный"),
    (dict(raw_patient_id=1001, raw_slot_id=None, doctor_id="doc-1",
          date_iso="2026-01-01", time_str="09:00"), "Не выбран корректный талон"),
    (dict(raw_patient_id=1001, raw_slot_id=0, doctor_id="doc-1",
          date_iso="2026-01-01", time_str="09:00"), "Не выбран корректный талон"),
    (dict(raw_patient_id=1001, raw_slot_id=1, doctor_id="",
          date_iso="2026-01-01", time_str="09:00"), "Не переданы параметры"),
    (dict(raw_patient_id=1001, raw_slot_id=1, doctor_id="doc-1",
          date_iso="", time_str="09:00"), "Не переданы параметры"),
    (dict(raw_patient_id=1001, raw_slot_id=1, doctor_id="doc-1",
          date_iso="2026-01-01", time_str=""), "Не переданы параметры"),
])
def test_invalid_input(kwargs, fragment):
    with pytest.raises(AppointmentBookingError) as exc:
        validate_booking_input(**kwargs)
    assert fragment in str(exc.value)
    assert exc.value.status_code == 400