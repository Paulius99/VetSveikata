"""Registracija, prisijungimas ir atsijungimas."""
import re

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8


def validate_account(email, full_name, password):
    errors = []
    if not EMAIL_RE.match(email):
        errors.append("Neteisingas el. pašto adresas.")
    if not full_name:
        errors.append("Įveskite vardą ir pavardę.")
    if len(password) < MIN_PASSWORD:
        errors.append(f"Slaptažodis turi būti bent {MIN_PASSWORD} simbolių.")
    if email and get_db().execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        errors.append("Naudotojas su tokiu el. paštu jau yra.")
    return errors


@bp.route("/registracija", methods=("GET", "POST"))
def register():
    """Savarankiškai registruotis gali tik augintinių šeimininkai."""
    form = request.form
    if request.method == "POST":
        email = form.get("email", "").strip().lower()
        full_name = form.get("full_name", "").strip()
        phone = form.get("phone", "").strip() or None
        password = form.get("password", "")
        errors = validate_account(email, full_name, password)
        if password != form.get("password2", ""):
            errors.append("Slaptažodžiai nesutampa.")
        if not errors:
            db = get_db()
            db.execute(
                "INSERT INTO users (email, password_hash, full_name, phone, role) VALUES (?, ?, ?, ?, 'owner')",
                (email, generate_password_hash(password), full_name, phone),
            )
            db.commit()
            flash("Registracija sėkminga. Prisijunkite.", "success")
            return redirect(url_for("auth.login"))
        for e in errors:
            flash(e, "danger")
    return render_template("auth/register.html", form=form)


@bp.route("/prisijungimas", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Neteisingas el. paštas arba slaptažodis.", "danger")
        elif not user["active"]:
            flash("Paskyra užblokuota. Kreipkitės į administratorių.", "danger")
        else:
            session.clear()
            session["user_id"] = user["id"]
            next_url = request.args.get("next", "")
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = url_for("main.index")
            return redirect(next_url)
    return render_template("auth/login.html")


@bp.route("/atsijungti", methods=("POST",))
def logout():
    session.clear()
    flash("Atsijungėte.", "info")
    return redirect(url_for("auth.login"))
