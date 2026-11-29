from datetime import date, timedelta
from typing import Any, Dict, List, Optional
from api_client import APIClient, APIError
from config import Config

class ScheduleServiceError(Exception):
    """Исключение при ошибке получения расписания из источника данных."""


def _build_upcoming_dates() -> List[Dict[str, str]]:
    """Формирует список ближайших рабочих дней от текущей даты."""
    weekdays_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    months_ru = [
        "", "янв", "фев", "мар", "апр", "мая", "июн",
        "июл", "авг", "сен", "окт", "ноя", "дек",
    ]
    today = date.today()
    days: List[Dict[str, str]] = []
    offset = 0
    while len(days) < 5:
        current = today + timedelta(days=offset)
        offset += 1
        if current.weekday() == 6:  # Пропускаем воскресенье
            continue
        days.append(
            {
                "iso": current.isoformat(),
                "short_date": current.strftime("%d.%m"),
                "human_date": f"{current.day} {months_ru[current.month]}",
                "weekday": "Сегодня" if current == today else weekdays_ru[current.weekday()],
            }
        )
    return days


def get_mock_schedule_catalog(simulate_error: bool = False) -> Dict[str, Any]:
    """
    Возвращает тестовый набор расписаний врачей (Этап 3).
    После получения спецификации API на Этапе 7 будет заменён запросами к МИС.
    """
    if simulate_error:
        raise ScheduleServiceError(
            "Не удалось получить расписание от медицинской информационной системы. "
            "Проверьте соединение или повторите попытку."
        )

    dates = _build_upcoming_dates()
    d0, d1, d2, d3, d4 = [d["iso"] for d in dates]

    doctors: List[Dict[str, Any]] = [
        {
            "id": "doc-101",
            "full_name": "Иванов Иван Иванович",
            "specialty_id": "therapy",
            "specialty_name": "Терапевт",
            "cabinet": "Кабинет 204",
            "area": "Участок № 3",
            "dates": dates,
            "slots_by_date": {
                d0: ["09:00", "09:30", "10:30", "12:00", "14:15", "15:30"],
                d1: ["08:30", "09:15", "11:00", "13:30", "16:00"],
                d2: ["10:00", "10:45", "11:30", "15:00"],
                d3: [],  # Демонстрация даты без свободных талонов
                d4: ["09:00", "11:15", "14:00", "16:30"],
            },
        },
        {
            "id": "doc-102",
            "full_name": "Смирнова Елена Викторовна",
            "specialty_id": "therapy",
            "specialty_name": "Терапевт",
            "cabinet": "Кабинет 208",
            "area": "Участок № 7",
            "dates": dates,
            "slots_by_date": {
                d0: ["11:15", "12:45", "16:15"],
                d1: ["09:00", "10:15", "11:45", "14:30"],
                d2: ["08:45", "09:30", "12:15", "15:45", "17:00"],
                d3: ["09:15", "10:30", "13:00"],
                d4: ["10:00", "11:30"],
            },
        },
        {
            "id": "doc-201",
            "full_name": "Петров Алексей Сергеевич",
            "specialty_id": "cardiology",
            "specialty_name": "Кардиолог",
            "cabinet": "Кабинет 312",
            "area": "Кардиологическое отделение",
            "dates": dates,
            "slots_by_date": {
                d0: ["10:00", "11:30", "14:00"],
                d1: [],
                d2: ["09:00", "10:30", "12:00", "15:30"],
                d3: ["09:30", "11:00", "14:30"],
                d4: ["10:15", "12:45"],
            },
        },
        {
            "id": "doc-301",
            "full_name": "Козлова Мария Андреевна",
            "specialty_id": "neurology",
            "specialty_name": "Невролог",
            "cabinet": "Кабинет 315",
            "area": "Неврологическое отделение",
            "dates": dates,
            "slots_by_date": {
                d0: ["09:15", "10:45", "13:15", "15:00"],
                d1: ["08:30", "10:00", "11:30"],
                d2: ["14:00", "15:15", "16:30"],
                d3: ["09:00", "10:15", "11:45"],
                d4: [],
            },
        },
        {
            "id": "doc-401",
            "full_name": "Соколов Дмитрий Николаевич",
            "specialty_id": "ophthalmology",
            "specialty_name": "Офтальмолог",
            "cabinet": "Кабинет 118",
            "area": "Диагностический блок",
            "dates": dates,
            "slots_by_date": {
                d0: ["08:45", "09:30", "11:00", "12:30", "14:45"],
                d1: ["09:15", "10:45", "15:15"],
                d2: ["10:00", "11:15", "13:45"],
                d3: ["08:30", "09:45", "12:00"],
                d4: ["11:00", "13:30", "15:00"],
            },
        },
        {
            "id": "doc-501",
            "full_name": "Волкова Наталья Олеговна",
            "specialty_id": "surgery",
            "specialty_name": "Хирург",
            "cabinet": "Кабинет 105",
            "area": "Хирургическое отделение",
            "dates": dates,
            "slots_by_date": {
                # Демонстрация врача, у которого все талоны на ближайшие дни разобраны
                d0: [],
                d1: [],
                d2: [],
                d3: [],
                d4: [],
            },
        },
    ]

    specialties = [
        {"id": "all", "name": "Все специалисты"},
        {"id": "therapy", "name": "Терапевт"},
        {"id": "cardiology", "name": "Кардиолог"},
        {"id": "neurology", "name": "Невролог"},
        {"id": "ophthalmology", "name": "Офтальмолог"},
        {"id": "surgery", "name": "Хирург"},
    ]

    return {
        "specialties": specialties,
        "doctors": doctors,
    }


def get_doctor_schedule(
    doctor_id: str,
    simulate_error: bool = False
) -> Optional[Dict[str, Any]]:

    catalog = get_schedule_catalog(
        simulate_error=simulate_error
    )

    for doctor in catalog["doctors"]:
        if doctor["id"] == doctor_id:
            return doctor

    return None


def get_api_schedule_catalog(simulate_error=False):
    if simulate_error:
        raise ScheduleServiceError(
            "Не удалось получить расписание."
        )

    try:
        api = APIClient()
        doctors = api.get_doctors()
        slots = api.get_schedule()

    except APIError as error:
        raise ScheduleServiceError(str(error)) from None

    weekdays = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

    months = [
        "", "янв", "фев", "мар", "апр", "мая", "июн",
        "июл", "авг", "сен", "окт", "ноя", "дек"
    ]

    specialty_ids = {
        "Терапевт": "therapy",
        "Хирург": "surgery",
        "Невролог": "neurology",
        "Кардиолог": "cardiology",
        "Офтальмолог": "ophthalmology"
    }

    specialties = [
        {"id": "all", "name": "Все специалисты"}
    ]

    result = []

    available_slots = [
        slot for slot in slots if slot["available"]
    ]

    try:
        schedule_dates = sorted({
            date.fromisoformat(slot["date"])
            for slot in available_slots
        })
    except ValueError:
        raise ScheduleServiceError(
            "API вернул некорректную дату"
        ) from None

    dates = []

    for day in schedule_dates:
        dates.append({
            "iso": day.isoformat(),
            "short_date": day.strftime("%d.%m"),
            "human_date": f"{day.day} {months[day.month]}",
            "weekday": (
                "Сегодня"
                if day == date.today()
                else weekdays[day.weekday()]
            )
        })

    for doctor in doctors:
        specialty = doctor["specialty"]

        specialty_id = specialty_ids.get(
            specialty, f"specialty-{specialty}"
        )

        if not any(
            item["id"] == specialty_id
            for item in specialties
        ):
            specialties.append({
                "id": specialty_id,
                "name": specialty
            })

        slot_details_by_date = {
            day["iso"]: [] for day in dates
        }

        for slot in available_slots:
            if slot["doctor_id"] == doctor["id"]:
                day = date.fromisoformat(
                    slot["date"]
                ).isoformat()

                slot_details_by_date[day].append({
                    "slot_id": slot["id"],
                    "time": slot["time"]
                })

        for day_slots in slot_details_by_date.values():
            day_slots.sort(
                key=lambda slot: slot["time"]
            )

        slots_by_date = {
            day: [slot["time"] for slot in day_slots]
            for day, day_slots in slot_details_by_date.items()
        }

        result.append({
            "id": str(doctor["id"]),
            "full_name": doctor["name"],
            "specialty_id": specialty_id,
            "specialty_name": specialty,
            "cabinet": doctor.get(
                "cabinet", "Не указан"
            ),
            "area": doctor.get(
                "area", "Не указан"
            ),
            "dates": dates,
            "slots_by_date": slots_by_date,
            "slot_details_by_date": slot_details_by_date
        })

    return {
        "specialties": specialties,
        "doctors": result
    }


def get_schedule_catalog(simulate_error=False):
    if Config.SCHEDULE_SOURCE == "api":
        return get_api_schedule_catalog(
            simulate_error=simulate_error
        )

    if Config.SCHEDULE_SOURCE == "mock":
        return get_mock_schedule_catalog(
            simulate_error=simulate_error
        )

    raise ScheduleServiceError(
        "Неизвестный источник расписания"
    )
