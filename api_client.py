import re
import requests

from config import Config


class APIError(Exception):
    def __init__(
        self,
        message,
        status_code=None,
        outcome_unknown=False
    ):
        super().__init__(message)

        self.status_code = status_code
        self.outcome_unknown = outcome_unknown


class APIClient:

    APPOINTMENT_ID_PATTERN = re.compile(r"[0-9]{6,}")

    DOCTOR_SCHEMA = {
        "id": int,
        "name": str,
        "specialty": str
    }

    SLOT_SCHEMA = {
        "id": int,
        "doctor_id": int,
        "date": str,
        "time": str,
        "available": bool
    }

    APPOINTMENT_SCHEMA = {
        "id": str,
        "patient_id": int,
        "slot_id": int,
        "doctor_id": int,
        "date": str,
        "time": str,
        "status": str
    }

    def __init__(self):
        self.base_url = Config.API_BASE_URL
        self.token = Config.API_TOKEN

        if not self.base_url or not self.token:
            raise APIError(
                "Не заданы параметры подключения к API"
            )

        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json"
        }

        self.timeout = (
            Config.API_CONNECT_TIMEOUT,
            Config.API_READ_TIMEOUT
        )

    def _validate_response(
        self, data, schema, many=False, expected_state=None
    ):
        if many:
            if not isinstance(data, list):
                raise APIError("API должен вернуть список")

            items = data
        else:
            items = [data]

        for item in items:
            if not isinstance(item, dict):
                raise APIError("API должен вернуть объект JSON")

            for field, field_type in schema.items():
                if field not in item:
                    raise APIError(
                        f"В ответе API отсутствует поле: {field}"
                    )

                if type(item[field]) is not field_type:
                    raise APIError(
                        f"Некорректный тип поля: {field}"
                    )

            if expected_state is not None:
                if item.get("status") != expected_state:
                    raise APIError(
                        "API вернул неожиданный статус записи"
                    )

        return data

    def _request(
        self,
        method,
        endpoint,
        *,
        expected_status=200,
        schema=None,
        many=False,
        expected_state=None,
        **kwargs
    ):
        url = f"{self.base_url}{endpoint}"

        changes_state = (
            (method == "POST" and endpoint == "/appointments")
            or method == "DELETE"
        )

        try:
            response = requests.request(
                method=method,
                url=url,
                headers=self.headers,
                timeout=self.timeout,
                allow_redirects=False,
                **kwargs
            )

        except requests.exceptions.Timeout:
            raise APIError(
                "Превышено время ожидания ответа API",
                outcome_unknown=changes_state
            ) from None

        except requests.exceptions.SSLError:
            raise APIError(
                "Ошибка защищённого соединения",
                outcome_unknown=changes_state
            ) from None

        except requests.exceptions.ConnectionError:
            raise APIError(
                "Не удалось подключиться к API",
                outcome_unknown=changes_state
            ) from None

        except requests.exceptions.RequestException:
            raise APIError(
                "Ошибка HTTP-запроса",
                outcome_unknown=changes_state
            ) from None

        if response.status_code != expected_status:
            raise APIError(
                f"Ошибка API: HTTP {response.status_code}",
                status_code=response.status_code,
                outcome_unknown=changes_state
            )

        content_type = (
            response.headers.get("Content-Type", "")
            .split(";", 1)[0]
            .strip()
            .lower()
        )

        if content_type != "application/json":
            raise APIError(
                "API вернул неподдерживаемый формат ответа",
                status_code=response.status_code,
                outcome_unknown=changes_state
            )

        try:
            data = response.json()

        except ValueError:
            raise APIError(
                "API вернул некорректный JSON",
                status_code=response.status_code,
                outcome_unknown=changes_state
            ) from None

        if schema is not None:
            try:
                self._validate_response(
                    data, schema, many, expected_state
                )

            except APIError as error:
                raise APIError(
                    str(error),
                    status_code=response.status_code,
                    outcome_unknown=changes_state
                ) from None

        return data

    def get_doctors(self):
        return self._request(
            "GET",
            "/doctors",
            schema=self.DOCTOR_SCHEMA,
            many=True
        )

    def get_schedule(self, doctor_id=None, selected_date=None):
        params = {}

        if doctor_id is not None:
            params["doctor_id"] = doctor_id

        if selected_date is not None:
            params["date"] = selected_date

        return self._request(
            "GET",
            "/schedule",
            params=params,
            schema=self.SLOT_SCHEMA,
            many=True
        )

    def create_appointment(self, patient_id, slot_id):
        return self._request(
            "POST",
            "/appointments",
            json={
                "patient_id": patient_id,
                "slot_id": slot_id
            },
            expected_status=201,
            schema=self.APPOINTMENT_SCHEMA,
            expected_state="active"
        )

    def search_appointments(self, patient_id):
        return self._request(
            "POST",
            "/appointments/search",
            json={
                "patient_id": patient_id
            },
            schema=self.APPOINTMENT_SCHEMA,
            many=True,
            expected_state="active"
        )

    def cancel_appointment(self, appointment_id, patient_id):
        if isinstance(appointment_id, bool) or appointment_id is None:
            raise APIError("Некорректный ID записи")

        appointment_id_str = str(appointment_id).strip()

        if not self.APPOINTMENT_ID_PATTERN.fullmatch(appointment_id_str):
            raise APIError(
                "Некорректный ID записи"
            )

        return self._request(
            "DELETE",
            f"/appointments/{appointment_id_str}",
            json={
                "patient_id": patient_id
            },
            schema=self.APPOINTMENT_SCHEMA,
            expected_state="cancelled"
        )