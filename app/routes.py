from datetime import datetime
from flask import Blueprint, current_app, jsonify, render_template

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Главная страница информационного терминала (Инфомат)."""
    current_app.logger.info("Открыта главная страница инфомата (/).")
    now = datetime.now()
    return render_template(
        "index.html",
        current_time=now.strftime("%H:%M"),
        current_date=now.strftime("%d.%m.%Y"),
    )


@main_bp.route("/health")
def health():
    """Технический endpoint проверки работоспособности сервиса."""
    return jsonify(
        {
            "status": "ok",
            "service": "infomat",
            "stage": 1,
        }
    )
