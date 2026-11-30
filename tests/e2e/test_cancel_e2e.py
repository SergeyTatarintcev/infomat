import pytest

pytestmark = pytest.mark.e2e


def test_cancel_full_flow(page, booked_appointment):
    page.goto("/cancel")
    page.wait_for_selector("#cancel-input")
    page.fill("#cancel-input", "1001")
    page.click("#btn-search")

    page.wait_for_selector(".appointment-card")
    page.click("[data-cancel-id]")
    page.wait_for_selector("#step-confirm-card:not([hidden])")
    page.click("#btn-confirm-cancel")

    page.wait_for_selector("#step-result-card:not([hidden])")
    assert "аннулирован" in page.inner_text("#result-details").lower()


def test_cancel_simulate_error(page, booked_appointment):
    page.goto("/cancel")
    page.click("#toggle-error-demo")
    page.fill("#cancel-input", "1001")
    page.click("#btn-search")

    page.wait_for_selector("#cancel-error-box:not([hidden])")