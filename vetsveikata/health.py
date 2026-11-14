"""2 modulis: e. sveikatos istorija (vizitų aprašymai, diagnozės, vaistai, tyrimai, vakcinacijos)."""
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .db import get_db
from .security import get_pet_or_403, login_required

bp = Blueprint("health", __name__)


def load_history(pet_id):
    return get_db().execute(
        "SELECT h.*, u.full_name AS vet_name, c.name AS clinic_name FROM health_records h "
        "JOIN vets v ON v.id = h.vet_id JOIN users u ON u.id = v.user_id JOIN clinics c ON c.id = v.clinic_id "
        "WHERE h.pet_id = ? ORDER BY h.record_date DESC, h.id DESC",
        (pet_id,),
    ).fetchall()


def load_vaccinations(pet_id):
    return get_db().execute(
        "SELECT vc.*, u.full_name AS vet_name FROM vaccinations vc JOIN vets v ON v.id = vc.vet_id "
        "JOIN users u ON u.id = v.user_id WHERE vc.pet_id = ? ORDER BY vc.given_on DESC",
        (pet_id,),
    ).fetchall()


@bp.route("/augintiniai/<int:pet_id>/istorija")
@login_required()
def history(pet_id):
    pet = get_pet_or_403(pet_id)
    return render_template("health/history.html", pet=pet, records=load_history(pet_id),
                           vaccinations=load_vaccinations(pet_id))


@bp.route("/augintiniai/<int:pet_id>/irasas", methods=("GET", "POST"))
@login_required("vet")
def add_record(pet_id):
    pet = get_pet_or_403(pet_id)
    db = get_db()
    appointment_id = request.values.get("appointment_id", type=int)
    appointment = None
    if appointment_id:
        appointment = db.execute(
            "SELECT * FROM appointments WHERE id = ? AND pet_id = ? AND vet_id = ?",
            (appointment_id, pet_id, g.vet["id"]),
        ).fetchone()
        if appointment is None:
            abort(404)
    if request.method == "POST":
        f = request.form
        description = f.get("description", "").strip()
        record_date = f.get("record_date") or date.today().isoformat()
        errors = []
        if not description:
            errors.append("Įveskite vizito aprašymą.")
        try:
            if date.fromisoformat(record_date) > date.today():
                errors.append("Įrašo data negali būti ateityje.")
        except ValueError:
            errors.append("Neteisinga data.")
        if not errors:
            db.execute(
                "INSERT INTO health_records (pet_id, vet_id, appointment_id, record_date, description, diagnosis, medications, test_results)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (pet_id, g.vet["id"], appointment_id, record_date, description,
                 f.get("diagnosis", "").strip() or None, f.get("medications", "").strip() or None,
                 f.get("test_results", "").strip() or None),
            )
            if appointment is not None:
                db.execute("UPDATE appointments SET status = 'done' WHERE id = ?", (appointment_id,))
            db.commit()
            flash("Sveikatos įrašas išsaugotas.", "success")
            return redirect(url_for("health.history", pet_id=pet_id))
        for e in errors:
            flash(e, "danger")
    return render_template("health/record_form.html", pet=pet, appointment=appointment, form=request.form,
                           today=date.today().isoformat())


@bp.route("/augintiniai/<int:pet_id>/vakcinacija", methods=("GET", "POST"))
@login_required("vet")
def add_vaccination(pet_id):
    pet = get_pet_or_403(pet_id)
    if request.method == "POST":
        f = request.form
        name = f.get("name", "").strip()
        given_on = f.get("given_on") or date.today().isoformat()
        next_due = f.get("next_due") or None
        errors = []
        if not name:
            errors.append("Įveskite vakcinos pavadinimą.")
        try:
            given = date.fromisoformat(given_on)
            if given > date.today():
                errors.append("Vakcinacijos data negali būti ateityje.")
            if next_due and date.fromisoformat(next_due) <= given:
                errors.append("Kitos vakcinacijos data turi būti vėlesnė už vakcinacijos datą.")
        except ValueError:
            errors.append("Neteisinga data.")
        if not errors:
            db = get_db()
            db.execute("INSERT INTO vaccinations (pet_id, vet_id, name, given_on, next_due) VALUES (?, ?, ?, ?, ?)",
                       (pet_id, g.vet["id"], name, given_on, next_due))
            db.commit()
            flash("Vakcinacija įrašyta.", "success")
            return redirect(url_for("health.history", pet_id=pet_id))
        for e in errors:
            flash(e, "danger")
    return render_template("health/vaccination_form.html", pet=pet, form=request.form, today=date.today().isoformat())


@bp.route("/pacientai")
@login_required("vet")
def patients():
    rows = get_db().execute(
        "SELECT p.*, u.full_name AS owner_name, MAX(a.starts_at) AS last_visit FROM pets p "
        "JOIN appointments a ON a.pet_id = p.id JOIN users u ON u.id = p.owner_id "
        "WHERE a.vet_id = ? AND a.status <> 'cancelled' GROUP BY p.id ORDER BY p.name",
        (g.vet["id"],),
    ).fetchall()
    return render_template("health/patients.html", rows=rows)
