from dataclasses import dataclass
from typing import Any, Dict, Optional
from uuid import uuid4

from api_client import APIClient, APIError
from config import Config


class AppointmentBookingError(Exception):
    """Ошибка оформления записи пациента на приём."""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        outcome_unknown: bool = False,
        slot_conflict: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.outcome_unknown = outcome_unknown
        self.slot_conflict = slot_conflict


@dataclass(frozen=True)
class BookingPayload:
    """Провалидированные входные данные для создания записи."""

    patient_id: int
    slot_id: Optional[int]
    doctor_id: str
    date_iso: str
    time_str: str


def validate_booking_input(
    raw_patient_id: Any,
    raw_slot_id: Any,
    doctor_id: Any = "",
    date_iso: Any = "",
    time_str: Any = "",
) -> BookingPayload:
    """Проверяет корректность введённых данных пациента и параметров талона."""
    patient_str = str(raw_patient_id or "").strip()
    if not patient_str:
        raise AppointmentBookingError(
            "Введите идентификатор пациента (ID карты / полиса).",
            status_code=400,
        )

    if not patient_str.isdigit():
        raise AppointmentBookingError(
            "Идентификатор пациента должен содержать только цифры.",
            status_code=400,
        )

    patient_id = int(patient_str)
    if patient_id <= 0:
        raise AppointmentBookingError(
            "Идентификатор пациента должен быть положительным числом.",
            status_code=400,
        )

    if patient_id > 999_999_999_999:
        raise AppointmentBookingError(
            "Указан слишком длинный идентификатор пациента.",
            status_code=400,
        )

    slot_id: Optional[int] = None
    slot_str = str(raw_slot_id if raw_slot_id is not None else "").strip()

    if Config.SCHEDULE_SOURCE == "api":
        if not slot_str or not slot_str.isdigit() or int(slot_str) <= 0:
            raise AppointmentBookingError(
                "Не выбран корректный талон расписания. Вернитесь к выбору времени.",
                status_code=400,
            )
        slot_id = int(slot_str)
    else:
        if slot_str.isdigit() and int(slot_str) > 0:
            slot_id = int(slot_str)

    return BookingPayload(
        patient_id=patient_id,
        slot_id=slot_id,
        doctor_id=str(doctor_id or "").strip(),
        date_iso=str(date_iso or "").strip(),
        time_str=str(time_str or "").strip(),
    )


def _recover_uncertain_booking(
    api: APIClient,
    payload: BookingPayload,
) -> Optional[Dict[str, Any]]:
    """
    При outcome_unknown=True проверяет через поиск записей пациента,
    не успела ли запись оформиться на стороне МИС до обрыва соединения.
    """
    try:
        active_appointments = api.search_appointments(payload.patient_id)
    except APIError:
        return None

    for item in active_appointments:
        if payload.slot_id is not None and item.get("slot_id") == payload.slot_id:
            return item
        if (
            payload.doctor_id
            and str(item.get("doctor_id")) == payload.doctor_id
            and item.get("date") == payload.date_iso
            and item.get("time") == payload.time_str
        ):
            return item

    return None


def _map_api_error(
    api: Optional[APIClient],
    error: APIError,
    payload: BookingPayload,
) -> AppointmentBookingError:
    """Преобразует техническую ошибку APIError в понятное сообщение для пациента."""
    if error.status_code == 409:
        return AppointmentBookingError(
            "К сожалению, это время приёма только что занял другой пациент. "
            "Вернитесь к расписанию и выберите другой свободный слот.",
            status_code=409,
            slot_conflict=True,
        )

    if error.status_code == 404:
        return AppointmentBookingError(
            "Выбранный талон не найден в расписании. "
            "Пожалуйста, вернитесь назад и обновите список свободного времени.",
            status_code=404,
            slot_conflict=True,
        )

    if error.status_code in (401, 403):
        return AppointmentBookingError(
            "Ошибка авторизации терминала в медицинской системе. "
            "Пожалуйста, обратитесь в регистратуру.",
            status_code=error.status_code,
        )

    if error.status_code == 400:
        return AppointmentBookingError(
            "Медицинская система отклонила запрос из-за некорректных данных. "
            "Проверьте введённый ID пациента.",
            status_code=400,
        )

    if error.outcome_unknown and error.status_code is None:
        return AppointmentBookingError(
            "Связь с медицинской системой прервалась при отправке заявки. "
            "Не оформляйте запись повторно — проверьте наличие талона в разделе "
            "«Отменить запись» или обратитесь в регистратуру.",
            outcome_unknown=True,
        )

    return AppointmentBookingError(
        f"{error}. Попробуйте повторить попытку через несколько секунд.",
        status_code=error.status_code,
        outcome_unknown=error.outcome_unknown,
    )


def book_patient_appointment(payload: BookingPayload) -> Dict[str, Any]:
    """
    Оформляет запись пациента на выбранный слот через внешний API (или в режиме mock).
    """
    if Config.SCHEDULE_SOURCE == "mock":
        return {
            "id": str(uuid4()),
            "patient_id": payload.patient_id,
            "slot_id": payload.slot_id or 0,
            "doctor_id": payload.doctor_id,
            "date": payload.date_iso,
            "time": payload.time_str,
            "status": "active",
            "source": "mock",
        }

    if Config.SCHEDULE_SOURCE != "api":
        raise AppointmentBookingError(
            "Некорректно настроен источник данных расписания в конфигурации."
        )

    if payload.slot_id is None:
        raise AppointmentBookingError(
            "Не передан идентификатор талона (slot_id).",
            status_code=400,
        )

    try:
        api = APIClient()
    except APIError as exc:
        raise AppointmentBookingError(str(exc)) from None

    try:
        appointment = api.create_appointment(
            patient_id=payload.patient_id,
            slot_id=payload.slot_id,
        )
        appointment["source"] = "api"
        return appointment
    except APIError as exc:
        if exc.outcome_unknown and exc.status_code is None:
            recovered = _recover_uncertain_booking(api, payload)
            if recovered is not None:
                recovered["source"] = "api"
                return recovered

        raise _map_api_error(api, exc, payload) from None