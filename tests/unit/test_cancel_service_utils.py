import pytest

from config import Config
from app.services.cancel_service import (
    _is_owner,
    find_patient_appointments,
    normalize_phone,
    parse_patient_id,
    mask_identifier,
    ValidationError,
    AppointmentNotFoundError,
)


@pytest.mark.parametrize("raw,expected", [
    ("+7 (999) 123-45-67", "79991234567"),
    ("8 999 123 45 67", "79991234567"),
    ("79991234567", "79991234567"),
    ("", ""),
    ("abc", ""),
])
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize("raw", [None, ""])
def test_parse_patient_id_empty(raw):
    assert parse_patient_id(raw) is None


@pytest.mark.parametrize("raw", ["abc", True, 1.5])
def test_parse_patient_id_invalid(raw):
    with pytest.raises(ValidationError):
        parse_patient_id(raw)


@pytest.mark.parametrize("raw", [0, -5])
def test_parse_patient_id_non_positive(raw):
    with pytest.raises(ValidationError):
        parse_patient_id(raw)


def test_mask_identifier():
    assert mask_identifier("") == "***"
    assert mask_identifier("12") == "***"
    assert mask_identifier("79991234567") == "79***67"


def test_is_owner_by_patient_id():
    apt = {"patient_id": 1, "phone": "", "booking_code": "abc", "id": "apt-1"}
    assert _is_owner(apt, patient_id=1)


def test_is_owner_by_phone_and_code():
    apt = {"patient_id": 1, "phone": "79991234567",
           "booking_code": "482910", "id": "apt-1001"}
    assert _is_owner(apt, norm_phone="79991234567")
    assert _is_owner(apt, booking_code="482910")
    # новое поведение: booking_code == appointment["id"]
    assert _is_owner(apt, booking_code="apt-1001")


def test_mock_mode_find(monkeypatch):
    monkeypatch.setattr(Config, "SCHEDULE_SOURCE", "mock")
    items = find_patient_appointments(patient_id=1)
    assert any(i["id"] == "apt-1001" for i in items)


def test_mock_mode_unknown_patient(monkeypatch):
    monkeypatch.setattr(Config, "SCHEDULE_SOURCE", "mock")
    with pytest.raises(AppointmentNotFoundError):
        find_patient_appointments(patient_id=999999)