
from datetime import datetime

from flask import Blueprint, current_app, jsonify, render_template, request

from app.services.appointment_service import (
    AppointmentBookingError,
    book_patient_appointment,
    validate_booking_input,
    verify_existing_booking,
)
from app.services.cancel_service import (
    AppointmentAlreadyCancelledError,
    AppointmentForbiddenError,
    AppointmentNotFoundError,
    CancelServiceError,
    ValidationError,
    cancel_patient_appointment,
    find_patient_appointments,
    mask_identifier,
)
from app.services.schedule_service import (
    ScheduleServiceError,
    get_doctor_schedule,
    get_schedule_catalog,
)


main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Главная страница информационного терминала."""
    current_app.logger.info("Открыта главная страница инфомата (/).")

    now = datetime.now()

    return render_template(
        "index.html",
        current_time=now.strftime("%H:%M"),
        current_date=now.strftime("%d.%m.%Y"),
    )


@main_bp.route("/info")
def info():
    """Этап 6: Информация о поликлинике."""
    current_app.logger.info("Открыт раздел информации о поликлинике (/info).")

    clinic = {
        "name": "Городская поликлиника №1",
        "address": "ул. Ленина, д. 10",
        "phone": "+7 (999) 123-45-67",
        "work_time": "Пн–Пт: 08:00–20:00",
        "email": "info@poliklinika.ru",
    }

    return render_template("info.html", clinic=clinic)


@main_bp.route("/schedule")
def schedule():
    """Этап 3: Страница просмотра расписания врачей."""
    current_app.logger.info("Открыт раздел «Расписание врачей» (/schedule).")

    now = datetime.now()

    return render_template(
        "schedule.html",
        current_time=now.strftime("%H:%M"),
        current_date=now.strftime("%d.%m.%Y"),
    )


@main_bp.route("/book")
def book_appointment():
    """Этап 4: Экран подтверждения выбранного приёма и ввода данных пациента."""
    doctor_id = request.args.get("doctor_id", "").strip()
    date_iso = request.args.get("date", "").strip()
    slot_id = request.args.get("slot_id", "").strip()
    slot_time = request.args.get("time", "").strip()

    now = datetime.now()

    doctor_info = None
    date_label = date_iso
    load_error = None

    if not doctor_id or not date_iso or not slot_time:
        load_error = (
            "Не переданы параметры выбранного приёма. "
            "Пожалуйста, выберите врача, дату и свободное время в расписании."
        )
    else:
        try:
            doctor_info = get_doctor_schedule(doctor_id=doctor_id)

            if doctor_info is None:
                load_error = "Выбранный врач не найден в актуальном расписании."
            else:
                matched_date = next(
                    (
                        item
                        for item in doctor_info.get("dates", [])
                        if item.get("iso") == date_iso
                    ),
                    None,
                )

                if matched_date:
                    date_label = (
                        f"{matched_date['human_date']} "
                        f"({matched_date['weekday']})"
                    )

        except ScheduleServiceError as exc:
            current_app.logger.error(
                "Ошибка загрузки данных врача при переходе на запись: %s",
                exc,
            )
            load_error = str(exc)

    current_app.logger.info("Открыт экран оформления записи (/book).")

    return render_template(
        "book.html",
        current_time=now.strftime("%H:%M"),
        current_date=now.strftime("%d.%m.%Y"),
        doctor=doctor_info,
        doctor_id=doctor_id,
        date_iso=date_iso,
        date_label=date_label,
        slot_id=slot_id,
        slot_time=slot_time,
        load_error=load_error,
    )


@main_bp.route("/api/appointments", methods=["POST"])
def api_create_appointment():
    """Этап 4: JSON-endpoint оформления записи пациента на приём."""
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        current_app.logger.warning(
            "Получен некорректный формат запроса на запись."
        )
        return jsonify({
            "status": "error",
            "message": "Некорректный формат запроса.",
        }), 400

    try:
        payload = validate_booking_input(
            raw_patient_id=data.get("patient_id"),
            raw_slot_id=data.get("slot_id"),
            doctor_id=data.get("doctor_id"),
            date_iso=data.get("date"),
            time_str=data.get("time"),
        )

        appointment = book_patient_appointment(payload)

        current_app.logger.info(
            "Запись на приём успешно оформлена."
        )

        return jsonify({
            "status": "ok",
            "appointment": appointment,
        }), 201

    except AppointmentBookingError as exc:
        current_app.logger.warning(
            "Ошибка при оформлении записи (status=%s, outcome_unknown=%s): %s",
            exc.status_code,
            exc.outcome_unknown,
            exc,
        )

        http_status = (
            exc.status_code
            if exc.status_code in (400, 404, 409)
            else 502
        )

        return jsonify({
            "status": "error",
            "message": str(exc),
            "slot_conflict": exc.slot_conflict,
            "outcome_unknown": exc.outcome_unknown,
        }), http_status


@main_bp.route("/api/appointments/check", methods=["POST"])
def api_check_appointment():
    """Этап 4: Проверка результата операции записи при неопределённом исходе."""
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        current_app.logger.warning(
            "Получен некорректный формат запроса на проверку записи."
        )
        return jsonify({
            "status": "error",
            "message": "Некорректный формат запроса.",
        }), 400

    try:
        payload = validate_booking_input(
            raw_patient_id=data.get("patient_id"),
            raw_slot_id=data.get("slot_id"),
            doctor_id=data.get("doctor_id"),
            date_iso=data.get("date"),
            time_str=data.get("time"),
        )

        existing = verify_existing_booking(payload)

        if existing is not None:
            current_app.logger.info(
                "Подтверждена ранее созданная запись при проверке."
            )

            return jsonify({
                "status": "ok",
                "found": True,
                "appointment": existing,
            }), 200

        current_app.logger.info(
            "Проверка подтвердила отсутствие записи; повторная отправка разрешена."
        )

        return jsonify({
            "status": "ok",
            "found": False,
            "message": (
                "Запись в медицинской системе не найдена. "
                "Теперь можно безопасно повторить отправку."
            ),
        }), 200

    except AppointmentBookingError as exc:
        current_app.logger.warning(
            "Ошибка при проверке статуса записи: %s",
            exc,
        )

        http_status = (
            exc.status_code
            if exc.status_code in (400, 404, 409)
            else 502
        )

        return jsonify({
            "status": "error",
            "message": str(exc),
            "outcome_unknown": True,
        }), http_status


@main_bp.route("/api/schedule")
def api_schedule():
    """JSON-endpoint получения списка специализаций, врачей и расписания."""
    simulate_error = request.args.get("simulate_error", "0") == "1"
    specialty_id = request.args.get("specialty", "all").strip()

    try:
        catalog = get_schedule_catalog(simulate_error=simulate_error)
        doctors = catalog["doctors"]

        if specialty_id and specialty_id != "all":
            doctors = [
                doctor
                for doctor in doctors
                if doctor["specialty_id"] == specialty_id
            ]

        doctor_cards = []

        for doc in doctors:
            total_free = sum(
                len(slots)
                for slots in doc["slots_by_date"].values()
            )

            next_available_date = None

            for date_item in doc["dates"]:
                if doc["slots_by_date"].get(date_item["iso"]):
                    next_available_date = (
                        f"{date_item['weekday']}, "
                        f"{date_item['human_date']}"
                    )
                    break

            doctor_cards.append({
                "id": doc["id"],
                "full_name": doc["full_name"],
                "specialty_id": doc["specialty_id"],
                "specialty_name": doc["specialty_name"],
                "cabinet": doc["cabinet"],
                "area": doc["area"],
                "total_free_slots": total_free,
                "next_available_date": next_available_date,
            })

        current_app.logger.info(
            "Загружен список врачей (специализация=%s, найдено=%d).",
            specialty_id,
            len(doctor_cards),
        )

        return jsonify({
            "status": "ok",
            "specialties": catalog["specialties"],
            "doctors": doctor_cards,
        })

    except ScheduleServiceError as exc:
        current_app.logger.error(
            "Ошибка получения списка расписаний: %s",
            exc,
        )

        return jsonify({
            "status": "error",
            "message": str(exc),
        }), 502


@main_bp.route("/api/schedule/<doctor_id>")
def api_doctor_schedule(doctor_id: str):
    """JSON-endpoint получения доступных дат и слотов времени выбранного врача."""
    simulate_error = request.args.get("simulate_error", "0") == "1"

    try:
        doctor = get_doctor_schedule(
            doctor_id=doctor_id,
            simulate_error=simulate_error,
        )

        if doctor is None:
            return jsonify({
                "status": "error",
                "message": "Выбранный врач не найден.",
            }), 404

        current_app.logger.info(
            "Загружено расписание врача."
        )

        return jsonify({
            "status": "ok",
            "doctor": doctor,
        })

    except ScheduleServiceError as exc:
        current_app.logger.error(
            "Ошибка получения расписания врача: %s",
            exc,
        )

        return jsonify({
            "status": "error",
            "message": str(exc),
        }), 502


@main_bp.route("/cancel")
def cancel_page():
    """Этап 5: Страница поиска и отмены записи."""
    current_app.logger.info("Открыт раздел «Отменить запись» (/cancel).")

    now = datetime.now()

    return render_template(
        "cancel.html",
        current_time=now.strftime("%H:%M"),
        current_date=now.strftime("%d.%m.%Y"),
    )


@main_bp.route("/api/cancel/search", methods=["POST"])
def api_cancel_search():
    """JSON-endpoint поиска записей пациента для отмены."""
    payload = request.get_json(silent=True) or {}

    phone = str(payload.get("phone", ""))
    booking_code = str(payload.get("booking_code", ""))
    patient_id = payload.get("patient_id")

    simulate_error = (
        request.args.get("simulate_error", "0") == "1"
        or bool(payload.get("simulate_error", False))
    )

    masked = mask_identifier(
        str(patient_id)
        if patient_id is not None
        else (phone or booking_code)
    )

    try:
        appointments = find_patient_appointments(
            phone=phone,
            booking_code=booking_code,
            patient_id=patient_id,
            simulate_error=simulate_error,
        )

        current_app.logger.info(
            "Поиск записей для отмены (id=%s): найдено %d.",
            masked,
            len(appointments),
        )

        return jsonify({
            "status": "ok",
            "appointments": appointments,
        })

    except ValidationError as exc:
        current_app.logger.warning(
            "Некорректные данные при поиске записей для отмены: %s",
            exc,
        )

        return jsonify({
            "status": "error",
            "code": "validation_error",
            "message": str(exc),
        }), 400

    except AppointmentNotFoundError as exc:
        current_app.logger.info(
            "Записи для отмены не найдены (id=%s).",
            masked,
        )

        return jsonify({
            "status": "error",
            "code": "not_found",
            "message": str(exc),
        }), 404

    except CancelServiceError as exc:
        current_app.logger.error(
            "Ошибка API при поиске записей: %s",
            exc,
        )

        return jsonify({
            "status": "error",
            "code": "api_error",
            "message": str(exc),
        }), 502


@main_bp.route("/api/cancel/confirm", methods=["POST"])
def api_cancel_confirm():
    """JSON-endpoint подтверждения отмены конкретной записи."""
    payload = request.get_json(silent=True) or {}

    appointment_id = str(payload.get("appointment_id", ""))
    phone = str(payload.get("phone", ""))
    booking_code = str(payload.get("booking_code", ""))
    patient_id = payload.get("patient_id")

    simulate_error = (
        request.args.get("simulate_error", "0") == "1"
        or bool(payload.get("simulate_error", False))
    )

    try:
        cancelled = cancel_patient_appointment(
            appointment_id=appointment_id,
            phone=phone,
            booking_code=booking_code,
            patient_id=patient_id,
            simulate_error=simulate_error,
        )

        current_app.logger.info(
            "Запись успешно отменена."
        )

        return jsonify({
            "status": "ok",
            "message": "Запись успешно отменена.",
            "appointment": cancelled,
        })

    except ValidationError as exc:
        current_app.logger.warning(
            "Некорректные данные при отмене записи: %s",
            exc,
        )

        return jsonify({
            "status": "error",
            "code": "validation_error",
            "message": str(exc),
        }), 400

    except AppointmentForbiddenError as exc:
        current_app.logger.warning(
            "Отклонена попытка отмены чужой записи."
        )

        return jsonify({
            "status": "error",
            "code": "forbidden",
            "message": str(exc),
        }), 403

    except AppointmentNotFoundError as exc:
        current_app.logger.warning(
            "Попытка отменить несуществующую запись."
        )

        return jsonify({
            "status": "error",
            "code": "not_found",
            "message": str(exc),
        }), 404

    except AppointmentAlreadyCancelledError as exc:
        current_app.logger.warning(
            "Попытка повторно отменить уже отменённую запись."
        )

        return jsonify({
            "status": "error",
            "code": "already_cancelled",
            "message": str(exc),
        }), 409

    except CancelServiceError as exc:
        current_app.logger.error(
            "Ошибка API при отмене записи: %s",
            exc,
        )

        return jsonify({
            "status": "error",
            "code": "api_error",
            "message": str(exc),
        }), 502


@main_bp.route("/health")
def health():
    """Технический endpoint проверки работоспособности сервиса."""
    return jsonify({
        "status": "ok",
        "service": "infomat",
        "stage": 5,
    })
