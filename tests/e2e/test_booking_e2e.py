import pytest

pytestmark = pytest.mark.e2e


def test_booking_full_flow(page):
    page.goto("/schedule")
    page.wait_for_selector(".doctor-card")
    page.click(".doctor-card")
    page.wait_for_selector(".date-card:not(.is-empty)")
    page.click(".date-card:not(.is-empty)")
    page.wait_for_selector(".slot-btn")
    page.click(".slot-btn")
    page.click("#btn-confirm-slot")

    page.wait_for_selector("#patient-id-input")
    page.fill("#patient-id-input", "1001")
    page.click("#btn-submit-booking")

    page.wait_for_selector("#booking-success-card:not([hidden])")
    assert "1001" in page.inner_text("#confirmed-patient-id")


def test_double_submit_blocked(page):
    page.goto("/schedule")
    page.click(".doctor-card")
    page.click(".date-card:not(.is-empty)")
    page.click(".slot-btn")
    page.click("#btn-confirm-slot")

    page.wait_for_selector("#patient-id-input")
    page.fill("#patient-id-input", "1001")

    page.dblclick("#btn-submit-booking")
    page.wait_for_selector("#booking-success-card:not([hidden])")

    assert page.locator("#btn-submit-booking").is_disabled()