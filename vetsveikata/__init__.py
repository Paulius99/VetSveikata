"""VetSveikata: gyvūnų e. sveikatos sistema (Flask + SQLite + Bootstrap)."""
import os

from flask import Flask, render_template


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("VETSVEIKATA_SECRET", "dev-raktas-tik-lokaliam-darbui"),
        DATABASE=os.path.join(app.instance_path, "vetsveikata.sqlite"),
        UPLOAD_FOLDER=os.path.join(app.instance_path, "uploads"),
        MAX_CONTENT_LENGTH=4 * 1024 * 1024,  # nuotraukos iki 4 MB
        CSRF_ENABLED=True,
        # El. pašto siuntimas. Jei MAIL_SERVER nenurodytas, laiškai įrašomi į sistemos laiškų dėžutę.
        MAIL_SERVER=os.environ.get("MAIL_SERVER"),
        MAIL_PORT=int(os.environ.get("MAIL_PORT", "587")),
        MAIL_USERNAME=os.environ.get("MAIL_USERNAME"),
        MAIL_PASSWORD=os.environ.get("MAIL_PASSWORD"),
        MAIL_SENDER=os.environ.get("MAIL_SENDER", "noreply@vetsveikata.lt"),
        VACCINATION_REMINDER_DAYS=14,
        APPOINTMENT_REMINDER_DAYS=2,
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    from . import db, security

    db.init_app(app)
    security.init_app(app)

    from . import admin, auth, health, main, pets, reminders, visits

    for module in (auth, main, pets, health, visits, reminders, admin):
        app.register_blueprint(module.bp)

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("error.html", code=403, message="Neturite teisės matyti šio puslapio."), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404, message="Puslapis nerastas."), 404

    @app.template_filter("status_lt")
    def status_lt(value):
        return {"booked": "Rezervuotas", "cancelled": "Atšauktas", "done": "Įvykęs"}.get(value, value)

    @app.template_filter("role_lt")
    def role_lt(value):
        return {"owner": "Šeimininkas", "vet": "Veterinaras", "admin": "Administratorius"}.get(value, value)

    return app
