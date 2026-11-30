import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from api_client import APIClient, APIError
from config import Config


class CancelServiceError(Exception):
    """Ошибка внешнего API при работе с отменой записи."""


class AppointmentNotFoundError(Exception):
    """Запись не найдена."""


class AppointmentForbiddenError(Exception):
    """Пациент не имеет прав на отмену этой записи."""


class AppointmentAlreadyCancelledError(Exception):
    """Запись уже была отменена ранее."""


class ValidationError(Exception):
    """Некорректные входные данные от пользователя."""


def _use_api() -> bool:
    return str(getattr(Config, "SCHEDULE_SOURCE", "mock")).strip().lower() == "api"


def _next_workday_iso(offset_days: int = 0) -> str:
    current = date.today() + timedelta(days=offset_days)
    while current.weekday() == 6:
        current += timedelta(days=1)
    return current.isoformat()


# Тестовые записи для режима SCHEDULE_SOURCE=mock
_MOCK_APPOINTMENTS: List[Dict[str, Any]] = [
    {
        "id": "apt-1001",
        "patient_id": 1,
        "booking_code": "482910",
        "phone": "79991234567",
        "patient_name": "Иванов Сергей Петрович",
        "doctor_id": "doc-101",
        "doctor_name": "Иванов Иван Иванович",
        "specialty_name": "Терапевт",
        "cabinet": "Кабинет 204",
        "date": _next_workday_iso(0),
        "time": "10:30",
        "status": "active",
    },
    {
        "id": "apt-1002",
        "patient_id": 1,
        "booking_code": "774512",
        "phone": "79991234567",
        "patient_name": "Иванов Сергей Петрович",
        "doctor_id": "doc-201",
        "doctor_name": "Петров Алексей Сергеевич",
        "specialty_name": "Кардиолог",
        "cabinet": "Кабинет 312",
        "date": _next_workday_iso(2),
        "time": "14:00",
        "status": "active",
    },
    {
        "id": "apt-1003",
        "patient_id": 1,
        "booking_code": "112233",
        "phone": "79991234567",
        "patient_name": "Иванов Сергей Петрович",
        "doctor_id": "doc-301",
        "doctor_name": "Козлова Мария Андреевна",
        "specialty_name": "Невролог",
        "cabinet": "Кабинет 315",
        "date": _next_workday_iso(1),
        "time": "11:30",
        "status": "cancelled",
    },
]


def normalize_phone(raw_phone: str) -> str:
    """Приводит номер телефона к формату 7XXXXXXXXXX."""
    digits = re.sub(r"\D", "", raw_phone or "")
    if len(digits) == 11 and digits.startswith("8"):
        digits = "7" + digits[1:]
    return digits


def parse_patient_id(raw_value: Any) -> Optional[int]:
    """Приводит patient_id к int или возвращает None, если поле не передано."""
    if raw_value is None or raw_value == "":
        return None
    if isinstance(raw_value, bool) or not isinstance(raw_value, (int, str)):
        raise ValidationError("ID пациента должен быть целым числом.")
    try:
        pid = int(raw_value)
    except (TypeError, ValueError):
        raise ValidationError("ID пациента должен быть целым числом.")
    if pid <= 0:
        raise ValidationError("ID пациента должен быть положительным числом.")
    return pid


def mask_identifier(value: str) -> str:
    """Маскирует телефон/код для безопасного логирования (без ПДн)."""
    if not value or len(value) <= 4:
        return "***"
    return f"{value[:2]}***{value[-2:]}"


def _is_owner(
    appointment: Dict[str, Any],
    norm_phone: str = "",
    booking_code: str = "",
    patient_id: Optional[int] = None,
) -> bool:
    if patient_id is not None and appointment.get("patient_id") == patient_id:
        return True
    if norm_phone and appointment["phone"] == norm_phone:
        return True
    if booking_code and (
        appointment["booking_code"] == booking_code
        or appointment["id"] == booking_code
    ):
        return True
    return False


def _get_doctors_map(client: APIClient) -> Dict[int, Dict[str, Any]]:
    try:
        doctors = client.get_doctors()
        return {doc["id"]: doc for doc in doctors}
    except APIError:
        return {}


def _format_api_appointment(
    apt: Dict[str, Any],
    doctors_map: Dict[int, Dict[str, Any]],
) -> Dict[str, Any]:
    doc = doctors_map.get(apt["doctor_id"], {})
    return {
        "id": apt["id"],
        "patient_id": apt["patient_id"],
        "booking_code": apt["id"],
        "doctor_name": doc.get("name", f"Врач #{apt['doctor_id']}"),
        "specialty_name": doc.get("specialty", "Специалист"),
        "cabinet": "Не указан",
        "date": apt["date"],
        "time": apt["time"],
        "status": apt["status"],
    }


def find_patient_appointments(
    phone: str = "",
    booking_code: str = "",
    patient_id: Any = None,
    simulate_error: bool = False,
) -> List[Dict[str, Any]]:
    """
    Идентификация пациента и получение списка его записей.
    В режиме SCHEDULE_SOURCE=api обращается к внешнему API через APIClient.
    """
    if simulate_error:
        raise CancelServiceError(
            "Не удалось получить данные о записях от медицинской информационной системы. "
            "Повторите попытку позже."
        )

    norm_phone = normalize_phone(phone)
    code = (booking_code or "").strip()
    pid = parse_patient_id(patient_id)

    if _use_api():
        if pid is None:
            raise ValidationError("Для поиска записей в системе укажите ID пациента.")

        try:
            client = APIClient()
            raw_appointments = client.search_appointments(pid)
        except APIError as exc:
            if exc.status_code == 400:
                raise ValidationError(str(exc)) from None
            raise CancelServiceError(
                f"Не удалось получить записи от МИС: {exc}"
            ) from None

        if code:
            raw_appointments = [
                apt for apt in raw_appointments if apt["id"] == code
            ]

        if not raw_appointments:
            raise AppointmentNotFoundError("Активные записи по указанным данным не найдены.")

        doctors_map = _get_doctors_map(client)
        return [_format_api_appointment(apt, doctors_map) for apt in raw_appointments]

    # Режим mock
    if not norm_phone and not code and pid is None:
        raise ValidationError("Укажите ID пациента, номер талона или номер телефона.")

    if norm_phone and len(norm_phone) != 11:
        raise ValidationError("Введите корректный номер телефона (11 цифр).")

    matched = [
        {
            "id": apt["id"],
            "patient_id": apt["patient_id"],
            "booking_code": apt["booking_code"],
            "doctor_name": apt["doctor_name"],
            "specialty_name": apt["specialty_name"],
            "cabinet": apt["cabinet"],
            "date": apt["date"],
            "time": apt["time"],
            "status": apt["status"],
        }
        for apt in _MOCK_APPOINTMENTS
        if _is_owner(apt, norm_phone, code, pid)
    ]

    if not matched:
        raise AppointmentNotFoundError("Записи по указанным данным не найдены.")

    return matched


def cancel_patient_appointment(
    appointment_id: str,
    phone: str = "",
    booking_code: str = "",
    patient_id: Any = None,
    simulate_error: bool = False,
) -> Dict[str, Any]:
    """
    Отмена конкретной записи с проверкой прав пациента.
    В режиме SCHEDULE_SOURCE=api отправляет DELETE /appointments/<id> через APIClient.
    """
    if simulate_error:
        raise CancelServiceError(
            "Не удалось отправить запрос на отмену в медицинскую информационную систему."
        )

    apt_id = (appointment_id or "").strip()
    norm_phone = normalize_phone(phone)
    code = (booking_code or "").strip()
    pid = parse_patient_id(patient_id)

    if not apt_id:
        raise ValidationError("Не указан идентификатор записи.")

    if _use_api():
        if pid is None:
            raise ValidationError("Для отмены записи требуется ID пациента.")

        try:
            client = APIClient()
            cancelled = client.cancel_appointment(apt_id, pid)
        except APIError as exc:
            if exc.status_code == 400 or "Некорректный ID записи" in str(exc):
                raise ValidationError(str(exc)) from None
            if exc.status_code == 404:
                raise AppointmentNotFoundError("Запись не найдена или принадлежит другому пациенту.") from None
            if exc.status_code == 409:
                raise AppointmentAlreadyCancelledError("Эта запись уже была отменена ранее.") from None
            raise CancelServiceError(
                f"Не удалось отменить запись в МИС: {exc}"
            ) from None

        doctors_map = _get_doctors_map(client)
        return _format_api_appointment(cancelled, doctors_map)

    # Режим mock
    if not norm_phone and not code and pid is None:
        raise ValidationError("Для отмены требуется ID пациента, номер талона или телефон.")

    for apt in _MOCK_APPOINTMENTS:
        if apt["id"] != apt_id:
            continue

        if not _is_owner(apt, norm_phone, code, pid):
            raise AppointmentForbiddenError("Нет прав на отмену этой записи.")

        if apt["status"] == "cancelled":
            raise AppointmentAlreadyCancelledError("Эта запись уже была отменена ранее.")

        apt["status"] = "cancelled"
        return {
            "id": apt["id"],
            "patient_id": apt["patient_id"],
            "doctor_name": apt["doctor_name"],
            "specialty_name": apt["specialty_name"],
            "date": apt["date"],
            "time": apt["time"],
            "status": apt["status"],
        }

    raise AppointmentNotFoundError("Запись не найдена.")