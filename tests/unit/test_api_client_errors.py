import pytest
import requests

from api_client import APIClient, APIError
from config import Config


def test_missing_credentials_raises(monkeypatch):
    monkeypatch.setattr(Config, "API_TOKEN", "")
    monkeypatch.setattr(Config, "API_BASE_URL", "http://x")
    with pytest.raises(APIError):
        APIClient()


def test_connection_error_is_outcome_unknown(monkeypatch):
    monkeypatch.setattr(Config, "API_TOKEN", "t")
    monkeypatch.setattr(Config, "API_BASE_URL", "http://127.0.0.1:1")
    monkeypatch.setattr(Config, "API_CONNECT_TIMEOUT", 0.2)
    monkeypatch.setattr(Config, "API_READ_TIMEOUT", 0.2)

    with pytest.raises(APIError) as exc:
        APIClient().create_appointment(1001, 1)

    assert exc.value.outcome_unknown is True
    assert exc.value.status_code is None


def test_timeout_is_outcome_unknown(monkeypatch, requests_mock):
    monkeypatch.setattr(Config, "API_TOKEN", "t")
    monkeypatch.setattr(Config, "API_BASE_URL", "http://x")
    monkeypatch.setattr(Config, "API_CONNECT_TIMEOUT", 0.2)
    monkeypatch.setattr(Config, "API_READ_TIMEOUT", 0.2)

    requests_mock.post("http://x/appointments", exc=requests.exceptions.Timeout)

    with pytest.raises(APIError) as exc:
        APIClient().create_appointment(1001, 1)

    assert exc.value.outcome_unknown is True


def test_read_does_not_mark_outcome_unknown(monkeypatch, requests_mock):
    monkeypatch.setattr(Config, "API_TOKEN", "t")
    monkeypatch.setattr(Config, "API_BASE_URL", "http://x")
    monkeypatch.setattr(Config, "API_CONNECT_TIMEOUT", 0.2)
    monkeypatch.setattr(Config, "API_READ_TIMEOUT", 0.2)

    requests_mock.get("http://x/doctors", exc=requests.exceptions.Timeout)

    with pytest.raises(APIError) as exc:
        APIClient().get_doctors()

    assert exc.value.outcome_unknown is False


def test_cancel_invalid_uuid_raises_before_request(monkeypatch):
    monkeypatch.setattr(Config, "API_TOKEN", "t")
    monkeypatch.setattr(Config, "API_BASE_URL", "http://x")
    with pytest.raises(APIError) as exc:
        APIClient().cancel_appointment("not-a-uuid", 1001)
    assert "Некорректный ID записи" in str(exc.value)