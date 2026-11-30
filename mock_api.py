import re
from threading import Lock
from flask import Flask, jsonify, request
from config import Config
from datetime import date, timedelta
from hmac import compare_digest
from time import sleep


app = Flask(__name__)
app.json.ensure_ascii = False

APPOINTMENT_ID_PATTERN = re.compile(r"[0-9]{6,}")


if not Config.API_TOKEN:
    raise RuntimeError("API_TOKEN не задан в конфигурации")


@app.route("/test/slow", methods=["GET"])
def test_slow():
    sleep(15)

    return jsonify({
        "message": "Сервер ответил"
    }), 200


@app.before_request
def check_authorization():
    auth_header = request.headers.get("Authorization", "")

    scheme, _, token = auth_header.partition(" ")

    if (
        scheme.lower() != "bearer"
        or not token
        or not compare_digest(
            token.encode("utf-8"),
            Config.API_TOKEN.encode("utf-8")
        )
    ):
        return jsonify({
            "error": "Ошибка авторизации"
        }), 401, {
            "WWW-Authenticate": "Bearer"
        }


doctors = [
    {
        "id": 1,
        "name": "Бедакуров Иван Иванович",
        "specialty": "Терапевт"
    },
    {
        "id": 2,
        "name": "Бедакуров Пётр Петрович",
        "specialty": "Хирург"
    },
    {
        "id": 3,
        "name": "Бедакурова Анна Сергеевна",
        "specialty": "Невролог"
    }
]


schedule = []

slot_id = 1

for doctor in doctors:
    for day in range(1, 4):
        appointment_date = date.today() + timedelta(days=day)

        for time in ["09:00", "10:30", "12:00"]:
            schedule.append({
                "id": slot_id,
                "doctor_id": doctor["id"],
                "date": appointment_date.isoformat(),
                "time": time,
                "available": True
            })

            slot_id += 1

appointments = []
next_appointment_id = 100000

appointments_lock = Lock()


@app.route("/doctors", methods=["GET"])
def get_doctors():
    return jsonify(doctors), 200


@app.route("/schedule", methods=["GET"])
def get_schedule():
    doctor_id = request.args.get("doctor_id")
    selected_date = request.args.get("date")

    result = [
        slot for slot in schedule
        if slot["available"]
    ]

    if doctor_id is not None:
        try:
            doctor_id = int(doctor_id)
        except ValueError:
            return jsonify({
                "error": "Некорректный ID врача"
            }), 400

        result = [
            slot for slot in result
            if slot["doctor_id"] == doctor_id
        ]

    if selected_date is not None:
        try:
            date.fromisoformat(selected_date)
        except ValueError:
            return jsonify({
                "error": "Некорректная дата"
            }), 400

        result = [
            slot for slot in result
            if slot["date"] == selected_date
        ]

    return jsonify(result), 200


@app.route("/appointments", methods=["POST"])
def create_appointment():
    global next_appointment_id

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Необходимо передать JSON"
        }), 400

    patient_id = data.get("patient_id")
    slot_id = data.get("slot_id")

    if type(patient_id) is not int or patient_id <= 0:
        return jsonify({
            "error": "Некорректный ID пациента"
        }), 400

    if type(slot_id) is not int or slot_id <= 0:
        return jsonify({
            "error": "Некорректный ID слота"
        }), 400

    with appointments_lock:
        slot = next(
            (item for item in schedule
             if item["id"] == slot_id),
            None
        )

        if slot is None:
            return jsonify({
                "error": "Приём не найден"
            }), 404

        if not slot["available"]:
            return jsonify({
                "error": "Приём уже занят"
            }), 409

        appointment_id = str(next_appointment_id)
        next_appointment_id += 1

        appointment = {
            "id": appointment_id,
            "patient_id": patient_id,
            "slot_id": slot_id,
            "doctor_id": slot["doctor_id"],
            "date": slot["date"],
            "time": slot["time"],
            "status": "active"
        }

        appointments.append(appointment)

        slot["available"] = False
    return jsonify(appointment), 201


@app.route("/appointments/search", methods=["POST"])
def search_appointments():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Необходимо передать JSON"
        }), 400

    patient_id = data.get("patient_id")

    if type(patient_id) is not int or patient_id <= 0:
        return jsonify({
            "error": "Некорректный ID пациента"
        }), 400

    with appointments_lock:
        result = [
            appointment.copy()
            for appointment in appointments
            if appointment["patient_id"] == patient_id
            and appointment["status"] == "active"
        ]

    return jsonify(result), 200


@app.route("/appointments/<appointment_id>", methods=["DELETE"])
def cancel_appointment(appointment_id):
    if not APPOINTMENT_ID_PATTERN.fullmatch(appointment_id):
        return jsonify({
            "error": "Некорректный ID записи"
        }), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Необходимо передать JSON"
        }), 400

    patient_id = data.get("patient_id")

    if type(patient_id) is not int or patient_id <= 0:
        return jsonify({
            "error": "Некорректный ID пациента"
        }), 400

    with appointments_lock:
        appointment = next(
            (
                item for item in appointments
                if item["id"] == appointment_id
                and item["patient_id"] == patient_id
            ),
            None
        )

        if appointment is None:
            return jsonify({
                "error": "Запись не найдена"
            }), 404

        if appointment["status"] == "cancelled":
            return jsonify({
                "error": "Запись уже отменена"
            }), 409

        slot = next(
            (
                item for item in schedule
                if item["id"] == appointment["slot_id"]
            ),
            None
        )

        if slot is None:
            return jsonify({
                "error": "Ошибка целостности расписания"
            }), 500

        appointment["status"] = "cancelled"
        slot["available"] = True

        result = appointment.copy()

    return jsonify(result), 200


@app.route("/test/bad-json", methods=["GET"])
def test_bad_json():
    return app.response_class(
        "Некорректный JSON",
        mimetype="application/json"
    )


@app.route("/test/bad-content", methods=["GET"])
def test_bad_content():
    return "Обычный текст", 200


@app.route("/test/missing-field", methods=["GET"])
def test_missing_field():
    return jsonify([
        {
            "id": 1,
            "name": "Тестовый врач"
        }
    ]), 200


@app.route("/test/wrong-type", methods=["GET"])
def test_wrong_type():
    return jsonify([
        {
            "id": "abc",
            "name": "Тестовый врач",
            "specialty": "Терапевт"
        }
    ]), 200


@app.route("/test/server-error", methods=["GET"])
def test_server_error():
    return jsonify({
        "error": "Внутренняя ошибка сервера"
    }), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001)