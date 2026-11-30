from dataclasses import dataclass
from typing import Any, Dict, Optional

from api_client import APIClient, APIError
from app.services.schedule_service import ScheduleServiceError, get_doctor_schedule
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
    patient_str = str(raw_patient_id if raw_patient_id is not None else "").strip()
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

    doctor_str = str(doctor_id or "").strip()
    date_str = str(date_iso or "").strip()
    time_val = str(time_str or "").strip()

    if not doctor_str or not date_str or not time_val:
        raise AppointmentBookingError(
            "Не переданы параметры выбранного врача, даты или времени приёма.",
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
        doctor_id=doctor_str,
        date_iso=date_str,
        time_str=time_val,
    )


def _verify_slot_matches_selection(payload: BookingPayload) -> None:
    """Проверяет на стороне сервера, что slot_id соответствует врачу, дате и времени."""
    try:
        doctor = get_doctor_schedule(doctor_id=payload.doctor_id)
    except ScheduleServiceError as exc:
        raise AppointmentBookingError(str(exc)) from None

    if doctor is None:
        raise AppointmentBookingError(
            "Выбранный врач не найден в расписании.",
            status_code=404,
            slot_conflict=True,
        )

    day_slots = doctor.get("slot_details_by_date", {}).get(payload.date_iso, [])
    matched_slot = next(
        (
            item
            for item in day_slots
            if item.get("slot_id") == payload.slot_id
            and item.get("time") == payload.time_str
        ),
        None,
    )

    if matched_slot is None:
        raise AppointmentBookingError(
            "Выбранный талон (slot_id) не соответствует указанному врачу, дате или времени приёма. "
            "Вернитесь к расписанию и выберите слот заново.",
            status_code=400,
            slot_conflict=True,
        )


def _matches_booking_payload(item: Dict[str, Any], payload: BookingPayload) -> bool:
    """Проверяет полное совпадение всех полей записи из API с параметрами заявки."""
    if not isinstance(item, dict):
        return False

    if payload.slot_id is None:
        return False

    item_patient_id = item.get("patient_id")
    item_slot_id = item.get("slot_id")
    item_doctor_id = item.get("doctor_id")
    item_date = item.get("date")
    item_time = item.get("time")
    item_status = item.get("status")

    if type(item_patient_id) is not int or item_patient_id != payload.patient_id:
        return False

    if type(item_slot_id) is not int or item_slot_id != payload.slot_id:
        return False

    if (
        item_doctor_id is None
        or isinstance(item_doctor_id, bool)
        or not payload.doctor_id
        or str(item_doctor_id).strip() != payload.doctor_id
    ):
        return False

    if (
        not isinstance(item_date, str)
        or not payload.date_iso
        or item_date.strip() != payload.date_iso
    ):
        return False

    if (
        not isinstance(item_time, str)
        or not payload.time_str
        or item_time.strip() != payload.time_str
    ):
        return False

    if item_status != "active":
        return False

    return True


def _recover_uncertain_booking(
    api: APIClient,
    payload: BookingPayload,
) -> Optional[Dict[str, Any]]:
    """
    Проверяет через поиск записей пациента, не была ли запись уже создана
    с полным соответствием параметров: patient_id, slot_id, doctor_id, date, time и status.
    """
    try:
        active_appointments = api.search_appointments(payload.patient_id)
    except APIError:
        return None

    for item in active_appointments:
        if _matches_booking_payload(item, payload):
            return item

    return None


def verify_existing_booking(payload: BookingPayload) -> Optional[Dict[str, Any]]:
    """
    Выполняет предварительную проверку результата операции записи в медицинском API
    перед разрешением повторной отправки (например, после обрыва связи браузер–Flask).
    """
    if Config.SCHEDULE_SOURCE != "api":
        raise AppointmentBookingError(
            "Для проверки записи в конфигурации должен быть включён режим SCHEDULE_SOURCE=api."
        )

    try:
        api = APIClient()
    except APIError as exc:
        raise AppointmentBookingError(str(exc)) from None

    try:
        active_appointments = api.search_appointments(payload.patient_id)
    except APIError as exc:
        raise AppointmentBookingError(
            "Не удалось проверить статус записи в медицинской системе. "
            "Повторите проверку или обратитесь в регистратуру.",
            status_code=exc.status_code,
            outcome_unknown=True,
        ) from None

    for item in active_appointments:
        if _matches_booking_payload(item, payload):
            item["source"] = "api"
            return item

    return None


def _map_api_error(error: APIError) -> AppointmentBookingError:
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
            "Повторная отправка заблокирована до проверки результата операции.",
            outcome_unknown=True,
        )

    return AppointmentBookingError(
        f"{error}. Попробуйте повторить попытку через несколько секунд.",
        status_code=error.status_code,
        outcome_unknown=error.outcome_unknown,
    )


def book_patient_appointment(payload: BookingPayload) -> Dict[str, Any]:
    """
    Оформляет запись пациента на выбранный слот через внешний API.
    """
    if Config.SCHEDULE_SOURCE != "api":
        raise AppointmentBookingError(
            "Для записи на приём в конфигурации должен быть включён режим SCHEDULE_SOURCE=api."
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

    # 1. Предварительно проверяем, не была ли запись уже создана по всем параметрам
    existing = _recover_uncertain_booking(api, payload)
    if existing is not None:
        existing["source"] = "api"
        return existing

    # 2. Проверяем на стороне сервера, что slot_id соответствует врачу, дате и времени
    _verify_slot_matches_selection(payload)

    try:
        appointment = api.create_appointment(
            patient_id=payload.patient_id,
            slot_id=payload.slot_id,
        )

        # 3. Контрольная сверка параметров созданной записи, вернувшейся из МИС
        if not _matches_booking_payload(appointment, payload):
            raise AppointmentBookingError(
                "Параметры оформленного в МИС талона не совпали с выбранным приёмом.",
                status_code=502,
            )

        appointment["source"] = "api"
        return appointment
    except APIError as exc:
        if exc.outcome_unknown and exc.status_code is None:
            recovered = _recover_uncertain_booking(api, payload)
            if recovered is not None:
                recovered["source"] = "api"
                return recovered

        raise _map_api_error(exc) from None