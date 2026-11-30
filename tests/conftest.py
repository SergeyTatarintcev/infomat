"""Общие фикстуры: живой mock_api, Flask app/test_client, live_app, browser для e2e."""
import os
import socket
import threading

import pytest
from werkzeug.serving import make_server


# ---------- Служебные ----------

def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _reset_mock_state(mock_api_module):
    from datetime import date, timedelta
    mock_api_module.appointments.clear()
    mock_api_module.schedule.clear()

    slot_id = 1
    for doctor in mock_api_module.doctors:
        for day in range(1, 4):
            d = date.today() + timedelta(days=day)
            for t in ("09:00", "10:30", "12:00"):
                mock_api_module.schedule.append({
                    "id": slot_id,
                    "doctor_id": doctor["id"],
                    "date": d.isoformat(),
                    "time": t,
                    "available": True,
                })
                slot_id += 1


# ---------- mock_api + Flask ----------

@pytest.fixture()
def mock_api_server(monkeypatch):
    from config import Config

    monkeypatch.setattr(Config, "API_TOKEN", "mock_test_token")
    monkeypatch.setattr(Config, "SCHEDULE_SOURCE", "api")
    monkeypatch.setattr(Config, "API_CONNECT_TIMEOUT", 0.5)
    monkeypatch.setattr(Config, "API_READ_TIMEOUT", 2.0)

    import mock_api
    _reset_mock_state(mock_api)

    port = _free_port()
    server = make_server("127.0.0.1", port, mock_api.app)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    monkeypatch.setattr(Config, "API_BASE_URL", f"http://127.0.0.1:{port}")

    try:
        yield port
    finally:
        server.shutdown()


@pytest.fixture()
def app(mock_api_server):
    from app import create_app
    application = create_app()
    application.config.update(TESTING=True)
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def live_app(mock_api_server):
    from app import create_app
    application = create_app()
    port = _free_port()
    server = make_server("127.0.0.1", port, application)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()


@pytest.fixture()
def booked_appointment(mock_api_server):
    from api_client import APIClient
    api = APIClient()
    slot = api.get_schedule()[0]
    return api.create_appointment(patient_id=1001, slot_id=slot["id"])


# ---------- Playwright: используем установленный Chrome ----------

# Каналы в порядке приоритета: Chrome → Edge → (последняя попытка) chromium
_BROWSER_CHANNELS = [
    os.environ.get("E2E_BROWSER_CHANNEL"),  # ручное переопределение
    "chrome",
    "msedge",
]


@pytest.fixture(scope="session")
def browser(playwright):
    """
    Переопределяем стандартную фикстуру pytest-playwright:
    используем уже установленный Chrome/Edge, не скачивая Chromium.
    """
    errors = []

    for channel in _BROWSER_CHANNELS:
        if not channel:
            continue
        try:
            browser = playwright.chromium.launch(
                channel=channel,
                headless=True,
            )
            print(f"[e2e] Используется браузер: {channel}")
            yield browser
            browser.close()
            return
        except Exception as exc:
            errors.append(f"{channel}: {exc}")

    # Последняя попытка — обычный chromium (вдруг он был установлен ранее)
    try:
        browser = playwright.chromium.launch(headless=True)
        print("[e2e] Используется chromium из кэша Playwright")
        yield browser
        browser.close()
        return
    except Exception as exc:
        errors.append(f"chromium: {exc}")

    pytest.skip(
        "Не найден ни один браузер для E2E. Установите Google Chrome, "
        "Microsoft Edge или выполните `playwright install chromium`. "
        "Детали: " + " | ".join(errors)
    )


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args, live_app):
    """Дефолтные настройки контекста для всех e2e-тестов."""
    return {
        **browser_context_args,
        "base_url": live_app,
        "ignore_https_errors": True,
    }